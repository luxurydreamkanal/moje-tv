"""Zdieľaný HTTP helper — reálne requesty, reálne kódy (R1).
Žiadne externé balíčky, len stdlib urllib."""
import gzip
import io
import json
import time
import urllib.error
import urllib.request

UA = "Mozilla/5.0 (X11; Linux x86_64) iptv-system/1.0"


def get(url: str, timeout: float = 10, headers: dict | None = None,
        retries: int = 1) -> tuple[int, bytes, dict]:
    """GET s opakovaniami. Vrátí (status_code, body, headers).
    Pri sieti vráti (0, b'', {})."""
    last = (0, b"", {})
    for attempt in range(retries + 1):
        req = urllib.request.Request(url, headers={"User-Agent": UA, **(headers or {})})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                body = resp.read()
                if resp.headers.get("Content-Encoding") == "gzip" or url.endswith(".gz"):
                    try:
                        body = gzip.decompress(body)
                    except OSError:
                        pass
                return resp.status, body, dict(resp.headers)
        except urllib.error.HTTPError as e:
            last = (e.code, e.read() if hasattr(e, "read") else b"", {})
        except Exception:
            last = (0, b"", {})
        if attempt < retries:
            time.sleep(1.5 * (attempt + 1))  # backoff
    return last


def get_json(url: str, timeout: float = 10, headers: dict | None = None):
    """GET a parsovanie JSON. None pri zlyhaní."""
    status, body, _ = get(url, timeout=timeout, headers=headers)
    if status != 200:
        return None
    try:
        return json.loads(body.decode("utf-8", errors="replace"))
    except json.JSONDecodeError:
        return None
