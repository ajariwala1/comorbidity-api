"""
In-memory cache for AI generated content.
Keyed by icd_code + section (for profiles) or chain hash (for chain explanations).
Resets on server restart — intentional for study consistency.
"""

from typing import Any

_cache: dict[str, Any] = {}


def make_disease_key(icd_code: str, gender: str, section: str) -> str:
    return f"disease:{gender}:{icd_code}:{section}"


def make_chain_key(icd_codes: list[str], gender: str) -> str:
    chain_str = "-".join(icd_codes)
    return f"chain:{gender}:{chain_str}"


def make_questions_key(icd_codes: list[str], gender: str) -> str:
    chain_str = "-".join(icd_codes)
    return f"questions:{gender}:{chain_str}"


def get(key: str) -> Any | None:
    return _cache.get(key)


def set(key: str, value: Any) -> None:
    _cache[key] = value


def delete(key: str) -> None:
    _cache.pop(key, None)


def clear() -> None:
    _cache.clear()


def stats() -> dict:
    return {
        "total_cached": len(_cache),
        "keys": list(_cache.keys())
    }