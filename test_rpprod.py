"""Test rpprod URL s offsetSeconds parametrom."""
import urllib.request
import urllib.error

URLS = [
    "http://rpprod.hbbtv.cdn.cra.cz:8080/hbbTV/cme-sk-canal-plus-sport2/live_fullhd?offsetSeconds=0",
    "http://rpprod.hbbtv.cdn.cra.cz:8080/hbbTV/cme-sk-sport1-sk/live_fullhd",
    "http://rpprod.hbbtv.cdn.cra.cz:8080/hbbTV/prima_sport/live_mq?offsetSeconds=0",
]

for url in URLS:
    print(f"\n=== {url.split('/')[-2]} ===")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=8) as r:
            body = r.read(8192)
            print(f"HTTP {r.status}, {len(body)} B")
            if len(body) > 0:
                print(f"prvé bajty: {body[:20].hex()}")
                print(f"TS 0x47: {body[0]==0x47}")
    except urllib.error.HTTPError as e:
        print(f"HTTP {e.code}")
        body = e.read(512) if hasattr(e, 'read') else b""
        if body:
            print(f"error body: {body[:100].decode('utf-8', errors='replace')}")
    except Exception as e:
        print(f"ERROR: {e}")
