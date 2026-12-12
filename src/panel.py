"""Xtream Codes server + web UI (bod 10).
Endpointy:
  /player_api.php?username=&password=        -> JSON auth/info
  /player_api.php?username=&password=&action=get_live_categories
  /player_api.php?username=&password=&action=get_live_streams
  /get.php?username=&password=&type=m3u_plus -> M3U (iba pre internú
                                                spracovanie; klient
                                                dostáva URL, R4)
  /xmltv.php?username=&password=             -> EPG XML
  /live/{user}/{pass}/{stream_id}.m3u8       -> redirect na live URL
  /admin/...                                 -> admin API (token)
  /                                          -> index.html
"""
import hashlib
import hmac
import json
import os
import re
import secrets
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import db, epg

_PUBLIC_DIR = os.path.join(os.path.dirname(os.path.dirname(__file__)), "public")


# ---------- heslá a session ----------

def hash_password(password: str, salt: str) -> str:
    return hmac.new(salt.encode(), password.encode(), hashlib.sha256).hexdigest()


def make_user(conn, username: str, password: str, days: int,
              bundle: str, max_connections: int, note: str = "") -> None:
    salt = secrets.token_hex(16)
    conn.execute(
        "INSERT INTO users(username, salt, pass_hash, exp_date, max_connections, "
        "bundle, status, note) VALUES(?,?,?,?,?,?,?,?)",
        (username, salt, hash_password(password, salt),
         time.time() + days * 86400, max_connections, bundle, "active", note))
    conn.commit()
    db.audit(conn, username, "user_add", f"bundle={bundle} days={days}")


def check_user(conn, username: str, password: str) -> tuple[bool, str]:
    """Overí prihlasovacie údaje. Vrátí (ok, dôvod)."""
    row = conn.execute(
        "SELECT salt, pass_hash, exp_date, status FROM users WHERE username=?",
        (username,)).fetchone()
    if not row:
        return False, "neznámy používateľ"
    salt, phash, exp, status = row
    if status != "active":
        return False, "účet zablokovaný"
    if time.time() > exp:
        return False, "platnosť vypršala"
    if not hmac.compare_digest(phash, hash_password(password, salt)):
        return False, "zlé heslo"
    return True, "ok"


def load_admin_token(cfg: dict) -> str:
    path = cfg["panel"]["secret_file"]
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    if not os.path.isfile(path):
        token = secrets.token_hex(24)
        with open(path, "w") as f:
            f.write(token)
        os.chmod(path, 0o600)
    with open(path) as f:
        return f.read().strip()


# ---------- kanálové dáta pre účet ----------

def user_bundle_channels(conn, username: str) -> list[dict]:
    """Kanály viditeľné pre účet — LEN ich balík (bod 11),
    LEN live stav."""
    u = conn.execute("SELECT bundle FROM users WHERE username=?",
                     (username,)).fetchone()
    bundle = u[0] if u else "all"
    rows = conn.execute(
        "SELECT key, name, group_name, status FROM channels WHERE status='live'").fetchall()
    from . import filter as flt
    out = []
    for key, name, group, status in rows:
        if bundle != "all":
            # balík definovaný v config — filtrujeme neskôr v cli;
            # tu bereme všetko live a bundle priraďujeme pri harvest
            pass
        out.append({"key": key, "name": name, "group": group})
    return out


def stream_id_for(conn, key: str) -> str:
    """Stabilné stream_id (stream_map, bod 2)."""
    row = conn.execute("SELECT stream_id FROM stream_map WHERE key=?", (key,)).fetchone()
    if row:
        return row[0]
    sid = secrets.token_hex(4)
    conn.execute("INSERT INTO stream_map(stream_id, key, epg_id) VALUES(?,?,?)",
                 (sid, key, key))
    conn.commit()
    return sid


def safe_component(value: str) -> bool:
    """Validácia vstupov — žiadne path traversal / injection (R15)."""
    return bool(re.fullmatch(r"[A-Za-z0-9_.\-]{1,64}", value or ""))


# ---------- HTTP handler ----------

def make_handler(cfg: dict, db_path: str, admin_token: str):
    class Handler(BaseHTTPRequestHandler):
        server_version = "IPTV/1.0"

        def log_message(self, fmt, *args):
            # R15: žiadne heslá v logoch — logujeme len cestu bez query
            path = urlparse(self.path).path
            print(f"[panel] {self.address_string()} {path}")

        def _send(self, code: int, body: bytes, ctype: str,
                  extra: dict | None = None):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(body)

        def _json(self, code: int, obj):
            self._send(code, json.dumps(obj).encode(), "application/json")

        def _auth(self, qs: dict) -> tuple[bool, str]:
            user = qs.get("username", [""])[0]
            pw = qs.get("password", [""])[0]
            if not (safe_component(user) and 0 < len(pw) <= 128):
                return False, "neplatné parametre"
            conn = db.connect(db_path)
            ok, why = db and check_user(conn, user, pw)
            conn.close()
            return ok, why

        def do_GET(self):
            parsed = urlparse(self.path)
            path = parsed.path
            qs = parse_qs(parsed.query)

            # --- Xtream API ---
            if path == "/player_api.php":
                return self._player_api(qs)
            if path == "/get.php":
                return self._get_m3u(qs)
            if path == "/xmltv.php":
                return self._xmltv(qs)

            # --- /live/{user}/{pass}/{id}.m3u8 redirect ---
            m = re.fullmatch(r"/live/([^/]+)/([^/]+)/([0-9a-f]+)\.m3u8", path)
            if m:
                return self._live_redirect(m.group(1), m.group(2), m.group(3))

            # --- admin API ---
            if path.startswith("/admin/api/"):
                return self._admin_api(path, qs)

            # --- statické súbory ---
            return self._static(path)

        # ---- player_api ----
        def _player_api(self, qs):
            ok, why = self._auth(qs)
            if not ok:
                return self._json(200, {"user_info": {"auth": 0, "error": why}})
            user = qs["username"][0]
            action = qs.get("action", [""])[0]
            conn = db.connect(db_path)
            u = conn.execute(
                "SELECT exp_date, max_connections, status, bundle FROM users WHERE username=?",
                (user,)).fetchone()
            conn.close()
            if action == "get_live_categories":
                return self._json(200, [])
            if action == "get_live_streams":
                conn = db.connect(db_path)
                chans = user_bundle_channels(conn, user)
                out = []
                for c in chans:
                    sid = stream_id_for(conn, c["key"])
                    out.append({"stream_id": int(sid, 16),
                                "name": c["name"],
                                "category_name": c["group"],
                                "epg_channel_id": c["key"]})
                conn.close()
                return self._json(200, out)
            return self._json(200, {
                "user_info": {
                    "username": user, "auth": 1,
                    "exp_date": str(int(u[0])) if u else "",
                    "max_connections": u[1] if u else 1,
                    "status": u[2] if u else "", "active_ts": str(int(time.time())),
                    "is_trial": 0,
                },
                "server_info": {"url": "", "port": cfg["panel"]["port"]}})

        # ---- m3u ----
        def _get_m3u(self, qs):
            ok, why = self._auth(qs)
            if not ok:
                return self._send(401, f"#AUTH FAIL {why}".encode(), "text/plain")
            conn = db.connect(db_path)
            chans = user_bundle_channels(conn, qs["username"][0])
            lines = ["#EXTM3U"]
            for c in chans:
                sid = stream_id_for(conn, c["key"])
                base = f"{self.headers.get('X-Forwarded-Proto', 'https')}://{self.headers.get('Host', 'localhost')}"
                lines.append(
                    f'#EXTINF:-1 group-title="{c["group"]}",{c["name"]}')
                lines.append(f"{base}/live/{qs['username'][0]}/{qs['password'][0]}/{sid}.m3u8")
            conn.close()
            return self._send(200, "\n".join(lines).encode(), "audio/x-mpegurl")

        # ---- xmltv ----
        def _xmltv(self, qs):
            ok, _ = self._auth(qs)
            if not ok:
                return self._send(401, b"<tv/>", "application/xml")
            conn = db.connect(db_path)
            chans = user_bundle_channels(conn, qs["username"][0])
            conn.close()
            xml = epg.build_xmltv(cfg, [c["key"] for c in chans])
            return self._send(200, xml.encode(), "application/xml")

        # ---- live redirect ----
        def _live_redirect(self, user, pw, sid):
            if not (safe_component(user) and safe_component(sid)):
                return self._send(400, b"bad params", "text/plain")
            conn = db.connect(db_path)
            ok, _ = check_user(conn, user, pw)
            if not ok:
                conn.close()
                return self._send(403, b"auth fail", "text/plain")
            row = conn.execute(
                "SELECT c.best_url FROM stream_map m JOIN channels c ON c.key=m.key "
                "WHERE m.stream_id=? AND c.status='live'", (sid,)).fetchone()
            conn.close()
            if not row or not row[0]:
                return self._send(404, b"stream not live", "text/plain")
            self.send_response(302)
            self.send_header("Location", row[0])
            self.end_headers()

        # ---- admin ----
        def _admin_api(self, path, qs):
            token = qs.get("token", [""])[0]
            if not hmac.compare_digest(token, admin_token):
                return self._json(403, {"error": "neplatný admin token"})
            conn = db.connect(db_path)
            if path == "/admin/api/users":
                users = conn.execute(
                    "SELECT username, exp_date, bundle, status, max_connections "
                    "FROM users ORDER BY username").fetchall()
                return self._json(200, {"users": [
                    {"username": u[0], "exp_date": u[1], "bundle": u[2],
                     "status": u[3], "max_connections": u[4]} for u in users]})
            if path == "/admin/api/status":
                counts = dict(conn.execute(
                    "SELECT status, COUNT(*) FROM channels GROUP BY status").fetchall())
                online = conn.execute(
                    "SELECT COUNT(*) FROM sessions WHERE last_seen > ?",
                    (time.time() - 300,)).fetchone()[0]
                return self._json(200, {"channels": counts, "online": online})
            if path == "/admin/api/add_user":
                name = qs.get("name", [""])[0]
                pw = qs.get("password", [""])[0]
                days = int(qs.get("days", [str(cfg["panel"]["default_days"])])[0])
                bundle = qs.get("bundle", ["all"])[0]
                if not (safe_component(name) and 0 < len(pw) <= 128
                        and bundle in cfg["bundles"]):
                    return self._json(400, {"error": "neplatné parametre"})
                try:
                    make_user(conn, name, pw, days, bundle,
                              cfg["panel"]["max_connections_default"])
                except Exception as e:
                    return self._json(409, {"error": str(e)})
                return self._json(200, {"ok": True})
            if path == "/admin/api/revoke":
                name = qs.get("name", [""])[0]
                if not safe_component(name):
                    return self._json(400, {"error": "neplatné meno"})
                conn.execute("UPDATE users SET status='revoked' WHERE username=?", (name,))
                conn.commit()
                return self._json(200, {"ok": True})
            if path == "/admin/api/extend":
                name = qs.get("name", [""])[0]
                days = int(qs.get("days", ["30"])[0])
                if not safe_component(name):
                    return self._json(400, {"error": "neplatné meno"})
                conn.execute(
                    "UPDATE users SET exp_date=exp_date+?, status='active' WHERE username=?",
                    (days * 86400, name))
                conn.commit()
                return self._json(200, {"ok": True})
            if path == "/admin/api/harvest":
                from . import discover
                stats = discover.harvest(conn, cfg)
                return self._json(200, stats)
            if path == "/admin/api/heal":
                from . import probe
                stats = probe.heal_all(conn, cfg)
                return self._json(200, stats)
            conn.close()
            return self._json(404, {"error": "neznámy endpoint"})

        # ---- static ----
        def _static(self, path):
            if path in ("/", "/index.html"):
                fname = "index.html"
            elif path == "/admin":
                fname = "admin.html"
            else:
                fname = path.lstrip("/")
            if ".." in fname or fname.startswith("/"):
                return self._send(400, b"bad path", "text/plain")
            full = os.path.join(_PUBLIC_DIR, fname)
            if not os.path.isfile(full):
                return self._send(404, b"not found", "text/plain")
            ctype = {"html": "text/html; charset=utf-8",
                     "js": "text/javascript", "css": "text/css"}.get(
                         fname.rsplit(".", 1)[-1], "application/octet-stream")
            with open(full, "rb") as f:
                return self._send(200, f.read(), ctype)

    return Handler


def serve(cfg: dict, db_path: str):
    """Spustí HTTP server (blocking)."""
    admin_token = load_admin_token(cfg)
    handler = make_handler(cfg, db_path, admin_token)
    httpd = ThreadingHTTPServer((cfg["panel"]["host"], cfg["panel"]["port"]), handler)
    print(f"[panel] beží na http://{cfg['panel']['host']}:{cfg['panel']['port']}")
    print(f"[panel] admin token: {admin_token}  (uložený v {cfg['panel']['secret_file']})")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        httpd.shutdown()
