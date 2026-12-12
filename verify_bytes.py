"""Byte-level verifikácia kanálov. Krok A: Range GET.
Krok B: HLS parse + segment download. Krok C: TS sync byte.
Krok D: klasifikácia. Všetko v jednom procese."""
import json
import sqlite3
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed

UA = "Mozilla/5.0 iptv-verify/1.0"
TIMEOUT = 8


def fetch_range(url, nbytes=8192):
    """Krok A: GET s Range bytes=0-(nbytes-1). Vrátí dict."""
    req = urllib.request.Request(url, headers={
        "User-Agent": UA, "Range": f"bytes=0-{nbytes-1}"})
    t0 = time.time()
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            first_byte_t = time.time() - t0
            body = r.read(nbytes)
            return {"status": r.status, "ctype": r.headers.get("Content-Type", ""),
                    "bytes": len(body), "body": body, "t_first": first_byte_t}
    except urllib.error.HTTPError as e:
        return {"status": e.code, "ctype": "", "bytes": 0, "body": b"",
                "t_first": time.time() - t0}
    except Exception as e:
        return {"status": 0, "ctype": "", "bytes": 0, "body": b"",
                "t_first": time.time() - t0, "err": str(e)[:80]}


def is_mpeg_ts(body):
    """Krok C: sync byte 0x47 na pozícii 0 alebo 188/204-násobku."""
    if len(body) < 188:
        return False
    for off in (0, 188):
        if off < len(body) and body[off] == 0x47:
            return True
    return False


def is_fmp4(body):
    return b"ftyp" in body[:64]


def check_hls_segment(playlist_body, base_url):
    """Krok B: parsovanie playlistu, stiahnutie prvého segmentu."""
    text = playlist_body.decode("utf-8", errors="replace")
    if "#EXTM3U" not in text:
        return None
    lines = text.splitlines()
    seg = None
    for i, line in enumerate(lines):
        if line.startswith("#") and i + 1 < len(lines):
            nxt = lines[i + 1].strip()
            if nxt and not nxt.startswith("#"):
                seg = nxt
                break
    if not seg:
        return None
    if not seg.startswith("http"):
        base = base_url.rsplit("/", 1)[0] + "/"
        seg = base + seg
    return fetch_range(seg, 16384)


def classify(url):
    """Kompletný reťazec A→B/C→D pre jednu URL."""
    a = fetch_range(url)
    result = {"url": url, "status": a["status"], "ctype": a["ctype"],
              "bytes": a["bytes"], "t_first": round(a["t_first"], 2),
              "class": "DEAD", "note": ""}
    if a["status"] in (403, 451):
        result["class"] = "GEO-LOCK"
        result["note"] = f"HTTP {a['status']}"
        return result
    if a["status"] in (404, 500, 502, 503) or a["status"] == 0:
        result["class"] = "DEAD"
        result["note"] = a.get("err", f"HTTP {a['status']}")
        return result
    if a["t_first"] > 5:
        result["class"] = "SLOW"
        result["note"] = f"prvy bajt {a['t_first']:.1f}s"
    body = a["body"]
    # HLS playlist?
    if b"#EXTM3U" in body[:2048] or "mpegurl" in a["ctype"]:
        seg = check_hls_segment(body, url)
        if seg is None:
            result["class"] = "BROKEN-HLS"
            result["note"] = "playlist bez segmentu"
            return result
        if seg["status"] not in (200, 206):
            result["class"] = "BROKEN-HLS"
            result["note"] = f"segment HTTP {seg['status']}"
            return result
        if seg["bytes"] < 5000:
            result["class"] = "EMPTY"
            result["note"] = f"segment {seg['bytes']} B"
            return result
        if is_mpeg_ts(seg["body"]) or is_fmp4(seg["body"]):
            result["class"] = "LIVE"
            result["note"] = f"segment {seg['bytes']} B, " + (
                "TS 0x47" if is_mpeg_ts(seg["body"]) else "fMP4")
            result["seg_bytes"] = seg["bytes"]
        else:
            result["class"] = "EMPTY"
            result["note"] = f"segment {seg['bytes']} B bez TS/fMP4 signat"
        return result
    # Priamy TS stream?
    if is_mpeg_ts(body) or is_fmp4(body):
        if a["bytes"] >= 5000:
            result["class"] = "LIVE"
            result["note"] = "priamy TS/fMP4"
        else:
            result["class"] = "EMPTY"
            result["note"] = f"{a['bytes']} B"
        return result
    # Geo hláška v tele?
    low = body[:2048].decode("utf-8", errors="replace").lower()
    if "geo" in low and ("block" in low or "restrict" in low):
        result["class"] = "GEO-LOCK"
        return result
    if a["bytes"] < 5000:
        result["class"] = "EMPTY"
        result["note"] = f"{a['bytes']} B"
    else:
        result["class"] = "LIVE"
        result["note"] = f"{a['bytes']} B neznámy typ"
    return result


def main():
    conn = sqlite3.connect("data/iptv.db")
    rows = conn.execute(
        "SELECT key, name, group_name, best_url FROM channels "
        "WHERE best_url != '' ORDER BY name").fetchall()
    print(f"kanálov s URL na overenie: {len(rows)}")
    results = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(classify, url): (key, name, grp)
                for key, name, grp, url in rows}
        for fut in as_completed(futs):
            key, name, grp = futs[fut]
            r = fut.result()
            r["name"] = name
            r["group"] = grp
            r["key"] = key
            results.append(r)
    results.sort(key=lambda r: r["name"])
    # Ulož do DB
    for r in results:
        cls = r["class"]
        status = "live" if cls == "LIVE" else "quarantine"
        conn.execute(
            "UPDATE channels SET status=?, last_try=? WHERE key=?",
            (status, time.time(), r["key"]))
    conn.commit()
    with open("data/verify_results.json", "w") as f:
        json.dump(results, f, ensure_ascii=False, indent=1)
    # Tabuľka
    print(f"\n{'Kanál':<42} {'Status':<12} {'Zdroj':<30} {'Bajty':<8} {'Čas':<6} Poznámka")
    for r in results:
        dom = r["url"].split("/")[2] if "//" in r["url"] else r["url"][:30]
        print(f"{r['name'][:42]:<42} {r['class']:<12} {dom[:30]:<30} "
              f"{r['bytes']:<8} {r['t_first']:<6} {r['note']}")
    counts = {}
    for r in results:
        counts[r["class"]] = counts.get(r["class"], 0) + 1
    print(f"\nSUMÁR: {counts}")


if __name__ == "__main__":
    main()
