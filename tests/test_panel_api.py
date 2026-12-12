"""Testy panel API — auth, user add, live streams."""
import json
import time
from urllib.parse import urlencode

from src import config, db, panel


def _setup(tmp_path):
    cfg = config.load()
    cfg["panel"]["secret_file"] = str(tmp_path / "secret")
    dbp = str(tmp_path / "t.db")
    conn = db.connect(dbp)
    panel.make_user(conn, "test", "heslo123", 7, "all", 2)
    conn.execute("INSERT INTO channels(key,name,group_name,status,best_url) "
                 "VALUES('abc','HBO','Movies','live','http://x/1.m3u8')")
    conn.commit()
    conn.close()
    token = panel.load_admin_token(cfg)
    handler = panel.make_handler(cfg, dbp, token)
    return cfg, dbp, token, handler


def _client(handler):
    from http.server import ThreadingHTTPServer
    import threading
    srv = ThreadingHTTPServer(("127.0.0.1", 0), handler)
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    port = srv.server_address[1]
    return srv, port


def _get(port, path):
    import urllib.request
    with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=5) as r:
        return r.status, r.read()


def test_auth_and_streams(tmp_path):
    cfg, dbp, token, handler = _setup(tmp_path)
    srv, port = _client(handler)
    try:
        # zlé heslo -> auth 0
        st, body = _get(port, "/player_api.php?" + urlencode({"username": "test", "password": "zle"}))
        d = json.loads(body)
        assert d["user_info"]["auth"] == 0
        # správne -> auth 1
        st, body = _get(port, "/player_api.php?" + urlencode({"username": "test", "password": "heslo123"}))
        d = json.loads(body)
        assert d["user_info"]["auth"] == 1
        # get_live_streams vráti kanál
        st, body = _get(port, "/player_api.php?" + urlencode(
            {"username": "test", "password": "heslo123", "action": "get_live_streams"}))
        streams = json.loads(body)
        assert len(streams) == 1 and streams[0]["name"] == "HBO"
        # admin bez toku -> 403
        try:
            _get(port, "/admin/api/users?token=zle")
            assert False
        except Exception as e:
            assert "403" in str(e)
        # admin s tokom -> zoznam
        st, body = _get(port, "/admin/api/users?" + urlencode({"token": token}))
        assert json.loads(body)["users"][0]["username"] == "test"
    finally:
        srv.shutdown()
