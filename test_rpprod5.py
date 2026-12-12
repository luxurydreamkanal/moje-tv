"""Hľadanie kanálov s iným prístupom."""
import urllib.request
import urllib.error

# Skúšam rôzne cesty
PATHS = [
    "/hbbTV/cme-sk-canal-plus-sport/live_mq",
    "/hbbTV/cme-sk-canal-plus-sport/live_fullhd",
    "/hbbTV/cme-sk-sport1/live_mq",
    "/hbbTV/cme-sk-sport2/live_mq",
    "/hbbTV/cme-sk-sport2-sk/live_mq",
    "/hbbTV/cme-sk-sport1-sk/live_mq",
]

for path in PATHS:
    url = f"http://rpprod.hbbtv.cdn.cra.cz:8080{path}?offsetSeconds=0"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            body = r.read(1024)
            if len(body) > 0 and body[0] == 0x47:
                print(f"✓ {path}")
    except urllib.error.HTTPError as e:
        pass
    except Exception:
        pass
