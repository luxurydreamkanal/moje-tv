"""Hľadanie všetkých fungujúcich kanálov na rpprod."""
import urllib.request
import urllib.error

# Skúšam všetky známe varianty
TESTS = [
    "prima_sport",
    "canal_plus_sport",
    "canal_plus_sport_2",
    "canal_plus_sport_3", 
    "canal_plus_sport_4",
    "canal_plus_sport_5",
    "canal_plus_sport_6",
    "canal_plus_sport_7",
    "canal_plus_sport_8",
    "sport1",
    "sport2",
    "joj_sport",
    "joj_sport_2",
]

for name in TESTS:
    url = f"http://rpprod.hbbtv.cdn.cra.cz:8080/hbbTV/{name}/live_mq?offsetSeconds=0"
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
