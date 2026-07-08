from datetime import datetime, timedelta
from typing import Callable, Any


_CACHE: dict[str, dict] = {}


def clear_cache(prefix: str | None = None) -> int:
    removed = 0

    for key in list(_CACHE.keys()):
        if prefix is None or key.startswith(prefix):
            _CACHE.pop(key, None)
            removed += 1

    return removed


def cached_call(key: str, ttl_seconds: int, fn: Callable[[], Any]) -> Any:
    now = datetime.now()
    item = _CACHE.get(key)

    if item:
        expires_at = item.get("expires_at")
        if expires_at and expires_at > now:
            return item.get("value")

    value = fn()
    _CACHE[key] = {
        "value": value,
        "expires_at": now + timedelta(seconds=max(1, int(ttl_seconds))),
        "created_at": now,
    }
    return value


def cache_info() -> dict:
    now = datetime.now()
    return {
        "size": len(_CACHE),
        "keys": [
            {
                "key": key,
                "expires_in_seconds": max(0, int((item.get("expires_at") - now).total_seconds()))
                if item.get("expires_at")
                else 0,
            }
            for key, item in _CACHE.items()
        ],
    }
