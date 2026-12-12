"""Overenie zvyšných 57 kanálov priamo z candidates."""
import json
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from verify_bytes import classify

conn = sqlite3.connect("data/iptv.db")
rows = conn.execute(
    "SELECT ch.key, ch.name, ch.group_name, c.url FROM channels ch "
    "JOIN candidates c ON c.key = ch.key "
    "WHERE ch.best_url = '' ORDER BY ch.name").fetchall()
print(f"kanálov bez URL na overenie: {len(rows)}")
results = []
with ThreadPoolExecutor(max_workers=8) as ex:
    futs = {ex.submit(classify, url): (key, name, grp)
            for key, name, grp, url in rows}
    for fut in as_completed(futs):
        key, name, grp = futs[fut]
        r = fut.result()
        r["name"], r["group"], r["key"] = name, grp, key
        results.append(r)
results.sort(key=lambda r: r["name"])
for r in results:
    if r["class"] == "LIVE":
        conn.execute("UPDATE channels SET best_url=?, status='live', last_try=? WHERE key=?",
                     (r["url"], time.time(), r["key"]))
        conn.execute("UPDATE candidates SET last_ok=? WHERE url=?", (time.time(), r["url"]))
    else:
        conn.execute("UPDATE channels SET status='quarantine', last_try=? WHERE key=?",
                     (time.time(), r["key"]))
conn.commit()
with open("data/verify_rest.json", "w") as f:
    json.dump(results, f, ensure_ascii=False, indent=1)
print(f"\n{'Kanál':<42} {'Status':<12} {'Zdroj':<30} {'Bajty':<8} {'Čas':<6} Poznámka")
for r in results:
    dom = r["url"].split("/")[2] if "//" in r["url"] else r["url"][:30]
    print(f"{r['name'][:42]:<42} {r['class']:<12} {dom[:30]:<30} "
          f"{r['bytes']:<8} {r['t_first']:<6} {r['note']}")
counts = {}
for r in results:
    counts[r["class"]] = counts.get(r["class"], 0) + 1
print(f"\nSUMÁR: {counts}")
