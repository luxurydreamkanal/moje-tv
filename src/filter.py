"""Filtrovanie: krajina (R5) + platené/zadarmo (R6) + balíky (bod 11)."""
import hashlib
import re

_CZ_SK_HINTS = ("czech", "cz", "slovak", "sk", "cesk", "čes", "slovens")


def _norm(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").lower()).strip()


def is_cz_sk(name: str, group: str, tvg_id: str) -> bool:
    """Kanál patrí do zoznamu len ak je CZ/SK (R5)."""
    hay = _norm(f"{name} {group} {tvg_id}")
    return any(h in hay for h in _CZ_SK_HINTS)


def is_free(name: str, group: str, free_keywords: list[str]) -> bool:
    """True ak kanál vyzerá ako zadarmo bežiace (R6) — vyhodíme."""
    hay = _norm(f"{name} {group}")
    for kw in free_keywords:
        kw = _norm(kw)
        if kw and re.search(rf"(?<![a-z0-9]){re.escape(kw)}(?![a-z])", hay):
            return True
    return False


def is_paid(name: str, group: str, paid_keywords: list[str]) -> bool:
    """True ak kanál vyzerá ako platený (R6)."""
    hay = _norm(f"{name} {group}")
    return any(kw and kw in hay for kw in (_norm(k) for k in paid_keywords))


def in_bundle(name: str, group: str, keywords: list[str]) -> bool:
    """Zaradenie do balíka. Prázdny zoznam kľúčov = všetko."""
    if not keywords:
        return True
    hay = _norm(f"{name} {group}")
    return any(kw and kw in hay for kw in (_norm(k) for k in keywords))


def channel_key(name: str, group: str) -> str:
    """Stabilný kľúč kanála — deterministický hash z mena."""
    return hashlib.sha1(_norm(f"{name}|{group}").encode()).hexdigest()[:16]
