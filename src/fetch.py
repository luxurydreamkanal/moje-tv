"""Sťahovanie a parsovanie M3U zoznamov."""
import re

from . import http

# #EXTINF:... group-title="X" tvg-id="Y" tvg-logo="Z",Názov
_EXTINF = re.compile(r"#EXTINF:-1(.*)$")
_ATTR = re.compile(r'([\w-]+)="([^"]*)"')


def parse_m3u(text: str) -> list[dict]:
    """Vráti zoznam {name, group, tvg_id, logo, url} z M3U textu."""
    out = []
    pending = None
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.upper().startswith("#EXTINF"):
            m = _EXTINF.search(line)
            attrs = dict(_ATTR.findall(m.group(1))) if m else {}
            # Názov je text za poslednou čiarkou
            name = ""
            if m:
                rest = m.group(1)
                if "," in rest:
                    name = rest.rsplit(",", 1)[1].strip()
            pending = {"name": name, "group": attrs.get("group-title", ""),
                       "tvg_id": attrs.get("tvg-id", ""), "logo": attrs.get("tvg-logo", "")}
        elif line.startswith("#"):
            continue
        elif pending is not None and (line.startswith("http") or line.startswith("rtmp")):
            pending["url"] = line
            out.append(pending)
            pending = None
    return out


def fetch(url: str, timeout: float = 15) -> list[dict]:
    """Stiahne M3U a sparsuje. [] pri zlyhaní."""
    status, body, _ = http.get(url, timeout=timeout)
    if status not in (200, 206):
        return []
    return parse_m3u(body.decode("utf-8", errors="replace"))
