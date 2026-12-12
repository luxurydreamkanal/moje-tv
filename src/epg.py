"""EPG grabber + XMLTV builder (bod 2). Stiahne XMLTV,
keshuje na disk, generuje /xmltv.php výstup."""
import gzip
import os
import time

from . import http

_CACHE_DIR = "data/epg_cache"


def _cache_path(url: str) -> str:
    name = str(abs(hash(url))) + ".xml"
    return os.path.join(_CACHE_DIR, name)


def fetch_epg(cfg: dict, force: bool = False) -> str | None:
    """Stiahne prvý fungujúci EPG zdroj, vráti XML ako text."""
    ttl = cfg["epg"].get("cache_ttl_sec", 43200)
    for url in cfg["epg"].get("urls", []):
        os.makedirs(_CACHE_DIR, exist_ok=True)
        path = _cache_path(url)
        if not force and os.path.isfile(path):
            age = time.time() - os.path.getmtime(path)
            if age < ttl:
                with open(path, "r", encoding="utf-8", errors="replace") as f:
                    return f.read()
        status, body, _ = http.get(url, timeout=60)
        if status in (200, 206) and body:
            if url.endswith(".gz"):
                try:
                    body = gzip.decompress(body)
                except OSError:
                    continue
            text = body.decode("utf-8", errors="replace")
            with open(path, "w", encoding="utf-8") as f:
                f.write(text)
            return text
    return None


def build_xmltv(cfg: dict, channel_names: list[str]) -> str:
    """Vráti XMLTV s <programme> elementmi. Ak EPG zdroj
    zlyhá, vygeneruje aspoň kostru s placeholder programami,
    aby /xmltv.php vždy vrátil platný XML (bod 14)."""
    xml = fetch_epg(cfg)
    if xml and "<programme" in xml:
        return xml
    # Fallback: minimálna kostra, aby klient nevidel prázdno
    now = int(time.time())
    start = now - (now % 3600)
    parts = ['<?xml version="1.0" encoding="UTF-8"?>', "<tv>"]
    for cid in channel_names:
        parts.append(f'<channel id="{cid}">{cid}</channel>')
        for i in range(2):
            s = start + i * 3600
            e = s + 3600
            parts.append(
                f'<programme start="{s:+05d}0000" stop="{e:+05d}0000" '
                f'channel="{cid}"><title>Program</title></programme>')
    parts.append("</tv>")
    return "\n".join(parts)
