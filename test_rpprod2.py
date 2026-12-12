"""Hľadanie správnych URL pre Canal+ Sport a Sport1 SK."""
import urllib.request
import urllib.error

# Skúšam rôzne varianty URL
VARIANTS = [
    "http://rpprod.hbbtv.cdn.cra.cz:8080/hbbTV/canal_plus_sport/live_mq",
    "http://rpprod.hbbtv.cdn.cra.cz:8080/hbbTV/canal_sport/live_mq",
    "http://rpprod.hbbtv.cdn.cra.cz:8080/hbbTV/sport1/live_mq",
    "http://rpprod.hbbtv.cdn.cra.cz:8080/hbbTV/sport1_sk/live_mq",
    "http://rpprod.hbbtv.cdn.cra.cz:8080/hbbTV/cme-sport1/live_mq",
    "http://rpprod.hbbtv.cdn.cra.cz:8080/hbbTV/cme_sport1/live_mq",
]

for url in VARIANTS:
    print(f"\n{url}")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            body = r.read(1024)
            print(f"  HTTP {r.status}, {len(body)} B, TS={body[0]==0x47 if body else 'n/a'}")
    except urllib.error.HTTPError as e:
        print(f"  HTTP {e.code}")
    except Exception as e:
        print(f"  ERROR: {str(e)[:50]}")
