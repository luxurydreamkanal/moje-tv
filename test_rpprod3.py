"""Hľadanie správnych kanálov na rpprod."""
import urllib.request
import urllib.error

# Skúšam rôzne mena kanálov
NAMES = [
    "canal_plus_sport", "canalplus_sport", "canal-sport",
    "sport1_sk", "sport2_sk", "joj_sport", "joj-sport",
    "canal_plus_sport_2", "canal_plus_sport_3",
]

for name in NAMES:
    url = f"http://rpprod.hbbtv.cdn.cra.cz:8080/hbbTV/{name}/live_mq"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            body = r.read(1024)
            if len(body) > 0 and body[0] == 0x47:
                print(f"✓ {name}: HTTP {r.status}, TS 0x47")
    except urllib.error.HTTPError as e:
        pass
    except Exception:
        pass

# Skúšam aj s offsetSeconds
for name in ["prima_sport", "canal_plus_sport", "sport1"]:
    url = f"http://rpprod.hbbtv.cdn.cra.cz:8080/hbbTV/{name}/live_mq?offsetSeconds=0"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=5) as r:
            body = r.read(1024)
            if len(body) > 0 and body[0] == 0x47:
                print(f"✓ {name} (offset): HTTP {r.status}, TS 0x47")
    except urllib.error.HTTPError as e:
        pass
    except Exception:
        pass
