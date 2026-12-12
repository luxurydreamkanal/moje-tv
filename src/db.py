"""SQLite schéma, migrácie, WAL mode. Všetky dotazy cez parametre
(ochrana proti SQL injection)."""
import os
import sqlite3
import threading
import time

_LOCK = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS channels(
    key TEXT PRIMARY KEY,          -- stabilný identifikátor kanála
    name TEXT NOT NULL,
    group_name TEXT DEFAULT '',
    country TEXT DEFAULT '',
    bundle TEXT DEFAULT '',
    status TEXT DEFAULT 'live',    -- live | quarantine | dead
    fails INTEGER DEFAULT 0,
    best_url TEXT DEFAULT '',
    last_ok REAL DEFAULT 0,
    last_try REAL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS candidates(
    key TEXT, url TEXT, source TEXT,
    discovered_at REAL, last_ok REAL,
    PRIMARY KEY(key, url)
);
CREATE TABLE IF NOT EXISTS sources(
    url TEXT PRIMARY KEY, kind TEXT,
    last_seen REAL, alive INTEGER DEFAULT 0, fail_count INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS users(
    username TEXT PRIMARY KEY, salt TEXT, pass_hash TEXT,
    exp_date REAL, max_connections INTEGER DEFAULT 2,
    bundle TEXT DEFAULT 'all', status TEXT DEFAULT 'active', note TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS sessions(
    token TEXT PRIMARY KEY, username TEXT, ip TEXT, last_seen REAL
);
CREATE TABLE IF NOT EXISTS stream_map(
    stream_id TEXT PRIMARY KEY, key TEXT, epg_id TEXT
);
CREATE TABLE IF NOT EXISTS live_url(
    stream_id TEXT PRIMARY KEY, url TEXT
);
CREATE TABLE IF NOT EXISTS audit(
    ts REAL, username TEXT, action TEXT, detail TEXT
);
CREATE TABLE IF NOT EXISTS meta(
    k TEXT PRIMARY KEY, v TEXT
);
"""


def connect(path: str) -> sqlite3.Connection:
    """Otvorí DB, zapne WAL, aplikuje schéma."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    conn = sqlite3.connect(path, timeout=30)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA busy_timeout=15000")
    conn.executescript(SCHEMA)
    conn.commit()
    return conn


def now() -> float:
    return time.time()


def audit(conn: sqlite3.Connection, username: str, action: str, detail: str = ""):
    """Záznam do auditu (bez citlivých údajov — R15)."""
    conn.execute("INSERT INTO audit(ts, username, action, detail) VALUES(?,?,?,?)",
                 (now(), username, action, detail))
    conn.commit()
