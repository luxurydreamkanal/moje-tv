"""Health test kanálov (R3): von smie len HTTP 200/206.
Karanténa a fallback podľa configu."""
import time

from . import http


def probe_url(url: str, timeout: float, retries: int,
              extra_headers: dict | None = None) -> bool:
    """True ak URL vráti 200/206. Inak False."""
    status, _, _ = http.get(url, timeout=timeout, retries=retries,
                            headers=extra_headers)
    return status in (200, 206)


def heal_channel(conn, cfg: dict) -> dict:
    """Otestuje kanál, aktualizuje status/fails/best_url.
    Vrátí slovník s výsledkom pre log."""
    return {"key": None}  # nahradené v discover/heal orchestrácii


def heal_all(conn, cfg: dict, limit: int | None = None) -> dict:
    """Prejde kanály v stave live/quarantine, otestuje,
    presunie do dead pri naplnení fail_limit.
    Vrátí štatistiky {tested, live, dead, quarantined}."""
    timeout = cfg["probe"]["timeout_sec"]
    retries = cfg["probe"]["retries"]
    fail_limit = cfg["probe"]["fail_limit"]
    quarantine_sec = cfg["probe"]["quarantine_sec"]
    stats = {"tested": 0, "live": 0, "dead": 0, "quarantined": 0}
    now = time.time()
    rows = conn.execute(
        "SELECT key, best_url, status, fails FROM channels "
        "WHERE status != 'dead' ORDER BY last_ok ASC LIMIT ?",
        (limit or 10_000,)).fetchall()
    for key, url, status, fails in rows:
        if not url:
            continue
        ok = probe_url(url, timeout, retries)
        stats["tested"] += 1
        if ok:
            conn.execute(
                "UPDATE channels SET status='live', fails=0, last_ok=?, last_try=? "
                "WHERE key=?", (now, now, key))
            stats["live"] += 1
        else:
            new_fails = fails + 1
            if new_fails >= fail_limit:
                conn.execute(
                    "UPDATE channels SET status='dead', fails=?, last_try=? WHERE key=?",
                    (new_fails, now, key))
                stats["dead"] += 1
            else:
                conn.execute(
                    "UPDATE channels SET status='quarantine', fails=?, last_try=? "
                    "WHERE key=?", (new_fails, now, key))
                stats["quarantined"] += 1
    conn.commit()
    return stats
