from collections.abc import Iterator
from functools import lru_cache
from typing import Any

import redis
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session, sessionmaker

from undercut.config import get_settings


@lru_cache
def get_engine() -> Engine:
    return create_engine(get_settings().database_url, pool_pre_ping=True)


@lru_cache
def _session_factory() -> sessionmaker[Session]:
    return sessionmaker(bind=get_engine(), expire_on_commit=False)


def redis_ping(url: str) -> bool:
    """True if Redis answers. redis-py 8's type hints are incomplete, so read it via Any."""
    lib: Any = redis
    client: Any = lib.Redis.from_url(url)
    try:
        return bool(client.ping())
    finally:
        client.close()


def get_session() -> Iterator[Session]:
    """FastAPI dependency: one session per request."""
    with _session_factory()() as session:
        yield session


# --- Redis: answer cache and rate-limit counters (typed wrappers; redis-py is read via Any) ----


@lru_cache
def _redis() -> Any:
    lib: Any = redis
    return lib.Redis.from_url(get_settings().redis_url, decode_responses=True)


def cache_get(key: str) -> str | None:
    value: Any = _redis().get(key)
    return None if value is None else str(value)


def cache_set(key: str, value: str, ttl_seconds: int) -> None:
    _redis().set(key, value, ex=ttl_seconds)


def count_hit(key: str, window_seconds: int) -> int:
    """Increment a fixed-window counter; the key expires with the window. Returns the new count."""
    pipe: Any = _redis().pipeline()
    pipe.incr(key)
    pipe.expire(key, window_seconds, nx=True)
    count: Any = pipe.execute()[0]
    return int(count)


def add_amount(key: str, amount: float, ttl_seconds: int) -> float:
    """Add to a running total; the key expires ttl_seconds after it is created. Returns the new total."""
    pipe: Any = _redis().pipeline()
    pipe.incrbyfloat(key, amount)
    pipe.expire(key, ttl_seconds, nx=True)
    total: Any = pipe.execute()[0]
    return float(total)
