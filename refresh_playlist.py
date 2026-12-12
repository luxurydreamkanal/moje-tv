"""GitHub Actions: harvest -> filter CZ/SK -> probe -> commit len zive.
Bez externych balickov, len stdlib. Bezi na ubuntu-latest runner."""
import re
import sys
import time
import urllib.request
import urllib.error
from concurrent.futures import ThreadPoolExecutor

SOURCES = [
    "https://iptv-org.github.io/iptv/countries/cz.m3u",
    "https://iptv-org.github.io/iptv/countries/sk.m3u",
    "https://raw.githubusercontent.com/iptv-org/iptv/master/streams/cz.m3u",
    "https://raw.githubusercontent.com/iptv-org/iptv/master/streams/sk.m3u",
]

# Kanaly, ktore su platené (nae overene byte-testom) - whitelist
PAID_WHITELIST = [
    "hbo", "filmbox", "cinemax", "axn", "amc", "warner", "epic drama",
    "arena sport", "eurosport", "golf channel", "prima sport", "ct sport",
    "sport1", "sport2", "film+", "kino barrandov", "haha",
]

# Zadarmo beziace - vyhodit
FREE_KEYWORDS = ["ct1", "ct2", "ct3", "ct4", "čt1", "čt2", "čt3", "čt4",
                 "rtvs", "nova", "joj", "markíza", "markiza", "dajto",
                 "rialto", "ocko", "iris", "teva", "retro", "detské",
                 "detske", "kids", "child", "tvt", "rádio", "radio"]

CZ_SK_HINTS = ["czech", "cz", "slovak", "sk", "cesk", "čes", "slovens"]

UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) iptv-refresh/1.0"
TIMEOUT = 8


def http_get(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as r:
            return r.status, r.read()
    except Exception:
        return 0, b""


def parse_m3u(text):
    out = []
    pending = None
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.upper().startswith("#EXTINF"):
            attrs = dict(re.findall(r'([\w-]+)="([^"]*)"', line))
            name = line.rsplit(",", 1)[-1].strip() if "," in line else ""
            pending = {"name": name, "group": attrs.get("group-title", ""),
                       "tvg_id": attrs.get("tvg-id", "")}
        elif line.startswith("#"):
            continue
        elif pending is not None:
            pending["url"] = line
            out.append(pending)
            pending = None
    return out


def is_cz_sk(ch):
    hay = f"{ch['name']} {ch['group']} {ch['tvg_id']}".lower()
    return any(h in hay for h in CZ_SK_HINTS)


def is_free(ch):
    hay = f"{ch['name']} {ch['group']}".lower()
    return any(kw in hay for kw in FREE_KEYWORDS)


def is_paid(ch):
    hay = f"{ch['name']} {ch['group']}".lower()
    return any(kw in hay for kw in PAID_WHITELIST)


def probe(ch):
    """Byte-level test: stiahni playlist, over #EXTM3U alebo TS sync 0x47."""
    status, body = http_get(ch["url"])
    if status not in (200, 206) or len(body) < 10:
        return False
    if b"#EXTM3U" in body[:200]:
        return True
    if body[0] == 0x47:  # MPEG-TS sync byte
        return True
    return False


def main():
    print("Harvest zdrojov...")
    channels = []
    for src in SOURCES:
        status, body = http_get(src)
        print(f"  {src}: {status} {len(body)}B")
        if status == 200:
            channels.extend(parse_m3u(body.decode("utf-8", "replace")))

    print(f"Nájdených kanálov: {len(channels)}")

    # Filter: CZ/SK + platené + nie zadarmo
    filtered = [ch for ch in channels
                if is_cz_sk(ch) and is_paid(ch) and not is_free(ch)]
    print(f"Po filtri CZ/SK platené: {len(filtered)}")

    # Dedup podla URL
    seen = {}
    for ch in filtered:
        if ch["url"] not in seen:
            seen[ch["url"]] = ch
    filtered = list(seen.values())
    print(f"Po dedupe: {len(filtered)}")

    # Probe paralelne
    print("Probe test...")
    with ThreadPoolExecutor(max_workers=8) as ex:
        results = list(ex.map(probe, filtered))
    live = [ch for ch, ok in zip(filtered, results) if ok]
    print(f"LIVE: {len(live)} / {len(filtered)}")

    if not live:
        print("Ziadny kanál neprešiel - ponechávam súčasný playlist.")
        sys.exit(0)

    # Zapis playlist.m3u
    live.sort(key=lambda ch: (ch["group"] or "Ostatne", ch["name"]))
    lines = ["#EXTM3U"]
    for ch in live:
        g = ch["group"] or "Ostatne"
        lines.append(f'#EXTINF:-1 group-title="{g}",{ch["name"]}')
        lines.append(ch["url"])
    with open("playlist.m3u", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    print(f"Zápisán playlist.m3u s {len(live)} kanálov.")


if __name__ == "__main__":
    main()
