"""Objava zdrojov (R2): overí URL z configu, pridá čerstvé
GitHub výsledky, zapíše všetko do DB s timestampom."""
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

from . import fetch, http

_GITHUB_API = "https://api.github.com/search/repositories"


def _github_headers(cfg: dict) -> dict:
    token = (cfg.get("sources", {}).get("github_token") or "").strip()
    return {"Authorization": f"Bearer {token}"} if token else {}


def check_sources(conn, cfg: dict) -> list[dict]:
    """Overí všetky URL zo sources.urls. Mŕtve označí, živé
    aktualizuje last_seen. Vrátí zoznam {url, alive}."""
    results = []
    now = time.time()
    for url in cfg["sources"]["urls"]:
        status, _, _ = http.get(url, timeout=15)
        alive = status in (200, 206)
        conn.execute(
            "INSERT INTO sources(url, kind, last_seen, alive, fail_count) "
            "VALUES(?,?,?,?,0) ON CONFLICT(url) DO UPDATE SET "
            "last_seen=excluded.last_seen, alive=excluded.alive, "
            "fail_count=CASE WHEN excluded.alive=1 THEN 0 ELSE sources.fail_count+1 END",
            (url, "m3u", now, 1 if alive else 0))
        results.append({"url": url, "alive": alive})
    conn.commit()
    return results


def github_search(conn, cfg: dict) -> list[str]:
    """Hľadá čerstvé IPTV zdroje cez GitHub API (R2).
    Výsledky ukladá do sources s kind=github."""
    ttl = cfg["sources"].get("github_cache_ttl_sec", 3600)
    cached = conn.execute("SELECT v FROM meta WHERE k='github_last_search'").fetchone()
    if cached and time.time() - float(cached[0]) < ttl:
        return []
    found = []
    headers = _github_headers(cfg)
    for query in cfg["sources"].get("github_queries", []):
        data = http.get_json(
            f"{_GITHUB_API}?q={query}&sort=updated&per_page=5",
            timeout=15, headers=headers)
        if not data:
            continue
        for item in data.get("items", []):
            readme_url = item.get("readme_url") or ""
            if readme_url:
                found.append(readme_url)
    conn.execute(
        "INSERT INTO meta(k, v) VALUES('github_last_search', ?) "
        "ON CONFLICT(k) DO UPDATE SET v=excluded.v", (str(time.time()),))
    conn.commit()
    return found


def harvest(conn, cfg: dict, limit_probe: int = 40) -> dict:
    """Kompletný objava+zbieranie: overí zdroje, stiahne M3U,
    filtruje CZ/SK + platené, uloží kandidátov a kanály.
    Vrátí štatistiky."""
    from . import filter as flt
    stats = {"sources_alive": 0, "sources_dead": 0, "entries": 0,
             "cz_sk": 0, "paid": 0, "stored": 0}
    for r in check_sources(conn, cfg):
        stats["sources_alive" if r["alive"] else "sources_dead"] += 1
    github_search(conn, cfg)
    now = time.time()
    for url in cfg["sources"]["urls"]:
        entries = fetch.fetch(url)
        stats["entries"] += len(entries)
        for e in entries:
            if not flt.is_cz_sk(e["name"], e["group"], e.get("tvg_id", "")):
                continue
            stats["cz_sk"] += 1
            if flt.is_free(e["name"], e["group"], cfg["free_keywords"]):
                continue
            if not flt.is_paid(e["name"], e["group"], cfg["paid_keywords"]):
                continue
            stats["paid"] += 1
            key = flt.channel_key(e["name"], e["group"])
            conn.execute(
                "INSERT OR IGNORE INTO candidates(key, url, source, discovered_at, last_ok) "
                "VALUES(?,?,?,?,0)", (key, e["url"], url, now))
            # Kanál evidujeme, pokiaľ nie je dead — live potvrdí probe
            conn.execute(
                "INSERT INTO channels(key, name, group_name, country, status, last_try) "
                "VALUES(?,?,?,?, 'quarantine', ?) "
                "ON CONFLICT(key) DO UPDATE SET name=excluded.name, "
                "group_name=excluded.group_name",
                (key, e["name"], e["group"],
                 "cz" if "czech" in e["name"].lower() or "cz" in e.get("tvg_id", "").lower() else "sk",
                 now))
            stats["stored"] += 1
    conn.commit()
    return stats


def assign_urls(conn, cfg: dict, limit: int = 30) -> int:
    """Priradí ku každému kanálu najlepšiu overenú URL (fallback,
    bod 13: mŕtvy zdroj → iný zdroj). Paralelne testuje URL,
    DB aktualizuje sekvenčne. Vrátí počet priradených."""
    from . import probe
    count = 0
    rows = conn.execute(
        "SELECT c.key, c.best_url FROM channels c "
        "WHERE c.status != 'dead' AND c.best_url = '' LIMIT ?",
        (limit,)).fetchall()
    
    # Načítam kandidátov sekvenčne (SQLite nie je thread-safe)
    key_cands = {}
    for key, _ in rows:
        cands = conn.execute(
            "SELECT url FROM candidates WHERE key=? ORDER BY last_ok DESC, discovered_at DESC",
            (key,)).fetchall()
        key_cands[key] = [u for (u,) in cands]
    
    # Paralelne testujem URL (bez DB)
    def _try_urls(urls):
        for url in urls:
            if probe.probe_url(url, cfg["probe"]["timeout_sec"], 0):
                return url
        return None
    
    results = {}
    with ThreadPoolExecutor(max_workers=cfg["probe"]["workers"]) as ex:
        futs = {ex.submit(_try_urls, key_cands[key]): key for key, _ in rows}
        for fut in as_completed(futs):
            key = futs[fut]
            url = fut.result()
            if url:
                results[key] = url
    
    # Sekvenčne aktualizujem DB
    for key, url in results.items():
        conn.execute(
            "UPDATE channels SET best_url=?, status='quarantine', last_try=? WHERE key=?",
            (url, time.time(), key))
        conn.execute("UPDATE candidates SET last_ok=? WHERE url=?",
                     (time.time(), url))
        count += 1
    conn.commit()
    return count
