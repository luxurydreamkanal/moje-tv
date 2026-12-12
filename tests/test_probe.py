"""Testy probe logiky (karanténa, fail_limit) — bez siete."""
from src import db, probe


def _cfg():
    return {"probe": {"timeout_sec": 1, "retries": 0, "quarantine_sec": 60,
                      "fail_limit": 2, "workers": 1}}


def test_fail_then_dead(tmp_path):
    conn = db.connect(str(tmp_path / "t.db"))
    conn.execute("INSERT INTO channels(key,name,status,fails,best_url) "
                 "VALUES('k1','Test','live',0,'http://127.0.0.1:1/x')")
    conn.commit()
    # Monkeypatch: URL, ktorá vždy zlyhá (port 1, nič nepočúva)
    s1 = probe.heal_all(conn, _cfg())
    assert s1["tested"] == 1
    row = conn.execute("SELECT status,fails FROM channels WHERE key='k1'").fetchone()
    assert row == ("quarantine", 1)
    s2 = probe.heal_all(conn, _cfg())
    row = conn.execute("SELECT status,fails FROM channels WHERE key='k1'").fetchone()
    assert row == ("dead", 2)
