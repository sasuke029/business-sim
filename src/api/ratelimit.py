"""Counting attempts in a time window (sign-ups, logins, emails sent).

Counts live in Redis, so they are shared by every API process and survive restarts.
In sync mode (tests, quick local use) they are kept in memory instead.
"""
import threading
import time
from functools import lru_cache

from .settings import get_settings

_memory: dict[str, tuple[int, float]] = {}
_lock = threading.Lock()


@lru_cache
def _redis():
    from redis import Redis
    return Redis.from_url(get_settings().redis_url)


def _use_memory() -> bool:
    return get_settings().queue_mode == "sync"


def hit(key: str, window_seconds: int) -> tuple[int, int]:
    """Count one attempt. Returns (attempts in this window, seconds until the window resets)."""
    key = f"bizsim:rl:{key}"
    if _use_memory():
        with _lock:
            count, reset = _memory.get(key, (0, 0.0))
            now = time.time()
            if now >= reset:
                count, reset = 0, now + window_seconds
            count += 1
            _memory[key] = (count, reset)
            return count, int(reset - now) + 1
    r = _redis()
    r.set(key, 0, ex=window_seconds, nx=True)
    pipe = r.pipeline()
    pipe.incr(key)
    pipe.ttl(key)
    count, ttl = pipe.execute()
    return int(count), max(int(ttl), 1)


def peek(key: str) -> tuple[int, int]:
    """Attempts so far and seconds until reset, without counting one."""
    key = f"bizsim:rl:{key}"
    if _use_memory():
        with _lock:
            count, reset = _memory.get(key, (0, 0.0))
            now = time.time()
            return (0, 0) if now >= reset else (count, int(reset - now) + 1)
    r = _redis()
    pipe = r.pipeline()
    pipe.get(key)
    pipe.ttl(key)
    count, ttl = pipe.execute()
    return int(count or 0), max(int(ttl), 0)


def clear(key: str) -> None:
    key = f"bizsim:rl:{key}"
    if _use_memory():
        with _lock:
            _memory.pop(key, None)
        return
    _redis().delete(key)


def reset_all_memory() -> None:
    """For tests."""
    with _lock:
        _memory.clear()
