"""Načítanie a validácia config.yaml. Všetky kľúče sú tu, nie v kóde."""
import os
import yaml

DEFAULT_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "config.yaml")

_REQUIRED = ("sources", "paid_keywords", "free_keywords", "country_codes",
             "bundles", "probe", "panel", "epg", "schedule")


class ConfigError(Exception):
    """Chýbajúci alebo neplatný kľúč v config.yaml."""


def load(path: str | None = None) -> dict:
    """Načíta config.yaml a skontroluje povinné kľúče."""
    path = path or os.environ.get("IPTV_CONFIG", DEFAULT_PATH)
    if not os.path.isfile(path):
        raise ConfigError(f"config.yaml neexistuje: {path}")
    with open(path, "r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f) or {}
    for key in _REQUIRED:
        if key not in cfg:
            raise ConfigError(f"config.yaml: chýba povinný kľúč '{key}'")
    # Defaulty, aby kód nikde nehardcoval čísla
    cfg.setdefault("probe", {})
    cfg["probe"].setdefault("timeout_sec", 8)
    cfg["probe"].setdefault("retries", 2)
    cfg["probe"].setdefault("quarantine_sec", 3600)
    cfg["probe"].setdefault("fail_limit", 3)
    cfg["probe"].setdefault("workers", 8)
    cfg.setdefault("panel", {})
    cfg["panel"].setdefault("host", "0.0.0.0")
    cfg["panel"].setdefault("port", 8090)
    cfg["panel"].setdefault("secret_file", "data/panel.secret")
    cfg["panel"].setdefault("session_ttl_sec", 86400)
    cfg["panel"].setdefault("max_connections_default", 2)
    cfg["panel"].setdefault("default_days", 30)
    cfg.setdefault("epg", {})
    cfg["epg"].setdefault("cache_ttl_sec", 43200)
    cfg.setdefault("schedule", {})
    cfg["schedule"].setdefault("harvest_every_sec", 21600)
    cfg["schedule"].setdefault("heal_every_sec", 1800)
    return cfg
