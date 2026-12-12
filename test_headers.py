"""Test rôznych HTTP hlavičiek pre kanály z rpprod.hbbtv.cdn.cra.cz."""
import urllib.request
import urllib.error

URLS = [
    "http://rpprod.hbbtv.cdn.cra.cz:8080/hbbTV/cme-sk-canal-plus-sport2/live_fullhd",
    "http://rpprod.hbbtv.cdn.cra.cz:8080/hbbTV/cme-sk-canal-plus-sport3/live_fullhd",
    "http://rpprod.hbbtv.cdn.cra.cz:8080/hbbTV/cme-sk-sport1/live_fullhd",
]

HEADERS = [
    ("default", {}),
    ("UA-Mozilla", {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"}),
    ("Referer-cra", {"Referer": "https://www.cra.cz/"}),
    ("Origin-cra-https", {"Origin": "https://www.cra.cz"}),
    ("Origin-cra-http", {"Origin": "http://www.cra.cz"}),
    ("X-Requested-With", {"X-Requested-With": "XMLHttpRequest"}),
    ("UA+Referer", {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "Referer": "https://www.cra.cz/"}),
    ("UA+Origin", {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)", "Origin": "https://www.cra.cz"}),
]

for url in URLS:
    print(f"\n=== {url.split('/')[-2]} ===")
    for name, hdrs in HEADERS:
        req = urllib.request.Request(url, headers=hdrs)
        try:
            with urllib.request.urlopen(req, timeout=8) as r:
                body = r.read(8192)
                print(f"{name:<20} HTTP {r.status}, {len(body)} B, TS={body[0]==0x47 if body else 'n/a'}")
        except urllib.error.HTTPError as e:
            print(f"{name:<20} HTTP {e.code}")
        except Exception as e:
            print(f"{name:<20} ERROR: {str(e)[:40]}")
