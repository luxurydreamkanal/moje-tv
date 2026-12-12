"""Plný playtest 3 kanálov: master playlist → segment → sync byte."""
import urllib.request

UA = "Mozilla/5.0 iptv-verify/1.0"

def get(url, n=65536):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.status, r.headers.get("Content-Type",""), r.read(n)

for name, url in [
    ("HBO", "http://88.212.15.50/live/test_hbo_hd_hevc/playlist.m3u8"),
    ("Arena Sport 1", "http://88.212.15.50/live/test_arena_sport_1/playlist.m3u8"),
    ("Eurosport 1", "http://88.212.7.14/live/test_eurosport1_hd/playlist.m3u8"),
]:
    print(f"\n===== {name} =====")
    print(f"URL: {url}")
    try:
        st, ct, body = get(url)
        print(f"master playlist: HTTP {st}, Content-Type: {ct}, {len(body)} bajtov")
        text = body.decode("utf-8", errors="replace")
        print("--- OBSAH PLAYLISTU (raw) ---")
        print(text.strip()[:600])
        # prvý segment
        lines = text.splitlines()
        seg = None
        for i, l in enumerate(lines):
            if l.startswith("#") and i+1 < len(lines) and not lines[i+1].startswith("#"):
                seg = lines[i+1].strip(); break
        if seg and not seg.startswith("http"):
            seg = url.rsplit("/",1)[0] + "/" + seg
        print(f"segment: {seg}")
        st2, ct2, body2 = get(seg)
        print(f"segment: HTTP {st2}, {len(body2)} bajtov")
        print(f"sync byte[0]: 0x{body2[0]:02x}  sync byte[188]: 0x{body2[188]:02x}" if len(body2)>188 else "príliš krátky")
        print(f"TS 0x47 signat: {body2[0]==0x47 or (len(body2)>188 and body2[188]==0x47)}")
        print(f"fMP4 ftyp: {b'ftyp' in body2[:64]}")
    except Exception as e:
        print(f"ZLYHANIE: {e}")
