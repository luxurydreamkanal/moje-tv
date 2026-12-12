"""Entrypoint: python -m src.cli <príkaz>"""
import argparse
import json
import secrets
import string
import sys
import time

from . import config, db, discover, filter as flt, probe, panel


def _db_path(cfg):
    return cfg["panel"].get("db_path", "data/iptv.db")


def cmd_harvest(cfg, args):
    conn = db.connect(_db_path(cfg))
    stats = discover.harvest(conn, cfg)
    assigned = discover.assign_urls(conn, cfg)
    print(json.dumps(stats, ensure_ascii=False))
    print(f"priradených URL: {assigned}")


def cmd_heal(cfg, args):
    conn = db.connect(_db_path(cfg))
    stats = probe.heal_all(conn, cfg, limit=args.limit)
    print(json.dumps(stats, ensure_ascii=False))


def cmd_status(cfg, args):
    conn = db.connect(_db_path(cfg))
    counts = dict(conn.execute(
        "SELECT status, COUNT(*) FROM channels GROUP BY status").fetchall())
    users = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    print(json.dumps({"channels": counts, "users": users}, ensure_ascii=False))


def cmd_user(cfg, args):
    conn = db.connect(_db_path(cfg))
    if args.action == "add":
        pw = args.password or "".join(
            secrets.choice(string.ascii_letters + string.digits) for _ in range(10))
        panel.make_user(conn, args.name, pw, args.days, args.bundle,
                     cfg["panel"]["max_connections_default"], args.note or "")
        print(f"používateľ {args.name} pridaný, heslo: {pw}")
    elif args.action == "list":
        for row in conn.execute(
                "SELECT username, exp_date, bundle, status FROM users"):
            print(row)
    elif args.action == "revoke":
        conn.execute("UPDATE users SET status='revoked' WHERE username=?", (args.name,))
        conn.commit()
        print(f"{args.name} zablokovaný")
    elif args.action == "extend":
        conn.execute("UPDATE users SET exp_date=exp_date+?, status='active' WHERE username=?",
                     (args.days * 86400, args.name))
        conn.commit()
        print(f"{args.name} predĺžený o {args.days} dní")


def cmd_serve(cfg, args):
    from . import panel
    panel.serve(cfg, _db_path(cfg))


def cmd_loop(cfg, args):
    """Slučka: harvest + heal podľa schedule z configu."""
    conn = db.connect(_db_path(cfg))
    next_h = next_e = 0.0
    while True:
        now = time.time()
        if now >= next_h:
            print("[loop] harvest", flush=True)
            try:
                discover.harvest(conn, cfg)
                discover.assign_urls(conn, cfg)
            except Exception as e:
                print(f"[loop] harvest zlyhal: {e}", flush=True)
            next_h = now + cfg["schedule"]["harvest_every_sec"]
        if now >= next_e:
            print("[loop] heal", flush=True)
            try:
                print("[loop]", probe.heal_all(conn, cfg), flush=True)
            except Exception as e:
                print(f"[loop] heal zlyhal: {e}", flush=True)
            next_e = now + cfg["schedule"]["heal_every_sec"]
        time.sleep(30)


def main(argv=None):
    cfg = config.load()
    p = argparse.ArgumentParser(prog="iptv")
    sub = p.add_subparsers(dest="cmd", required=True)

    sub.add_parser("harvest")
    heal = sub.add_parser("heal")
    heal.add_argument("--limit", type=int, default=None)
    sub.add_parser("status")
    sub.add_parser("serve")
    sub.add_parser("loop")
    u = sub.add_parser("user")
    u.add_argument("action", choices=["add", "list", "revoke", "extend"])
    u.add_argument("--name")
    u.add_argument("--password")
    u.add_argument("--days", type=int, default=cfg["panel"]["default_days"])
    u.add_argument("--bundle", default="all")
    u.add_argument("--note", default="")

    args = p.parse_args(argv)
    {"harvest": cmd_harvest, "heal": cmd_heal, "status": cmd_status,
     "serve": cmd_serve, "loop": cmd_loop, "user": cmd_user}[args.cmd](cfg, args)


if __name__ == "__main__":
    main()
