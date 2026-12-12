"""Hľadanie kanálov na rpprod s iným prístupom."""
import urllib.request
import urllib.error

# Skúšam rôzne varianty s offsetSeconds
TESTS = [
    "cme-sk-canal-plus-sport",
    "cme-sk-canal-plus-sport2",
    "cme-sk-canal-plus-sport3",
    "cme-sk-canal-plus-sport4",
    "cme-sk-canal-plus-sport5",
    "cme-sk-canal-plus-sport6",
    "cme-sk-canal-plus-sport7",
    "cme-sk-canal-plus-sport8",
    "cme-sk-sport1",
    "cme-sk-sport2",
    "cme-sk-sport1-sk",
    "cme-sk-sport2-sk",
]

for name in TESTS:
    url = f"http://rpprod.hbbtv.cdn.cra.cz:8080/hbbTV/{name}/live_fullhd?offsetSeconds=0"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            body = r.read(1024)
            if len(body) > 0 and body[0] == 0x47:
                print(f"✓ {name}")
    except urllib.error.HTTPError as e:
        pass
    except Exception:
        pass
