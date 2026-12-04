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


# --- Redis: answer cache and rate-limit buckets (typed wrappers; redis-py is read via Any) ----


@lru_cache
def _redis() -> Any:
    lib: Any = redis
    return lib.Redis.from_url(get_settings().redis_url, decode_responses=True)


def cache_get(key: str) -> str | None:
    value: Any = _redis().get(key)
    return None if value is None else str(value)


def cache_set(key: str, value: str, ttl_seconds: int) -> None:
    _redis().set(key, value, ex=ttl_seconds)


# One step in Redis so the API's workers can't both take the last token. Redis's own clock, so workers agree.
_TAKE_TOKEN = """
local capacity, rate = tonumber(ARGV[1]), tonumber(ARGV[2])
local t = redis.call('TIME')
local now = tonumber(t[1]) + tonumber(t[2]) / 1e6
local v = redis.call('HMGET', KEYS[1], 'tokens', 'ts')
local tokens = math.min(capacity, (tonumber(v[1]) or capacity) + (now - (tonumber(v[2]) or now)) * rate)
local ok = 0
if tokens >= 1 then tokens = tokens - 1; ok = 1 end
redis.call('HSET', KEYS[1], 'tokens', tostring(tokens), 'ts', tostring(now))
redis.call('EXPIRE', KEYS[1], math.ceil(capacity / rate))
return ok
"""


def take_token(key: str, capacity: int, refill_per_second: float) -> bool:
    """Token bucket: take one token if there is one. A new or expired key starts full."""
    ok: Any = _redis().eval(_TAKE_TOKEN, 1, key, capacity, refill_per_second)
    return bool(ok)


def add_amount(key: str, amount: float, ttl_seconds: int) -> float:
    """Add to a running total; the key expires ttl_seconds after it is created. Returns the new total."""
    pipe: Any = _redis().pipeline()
    pipe.incrbyfloat(key, amount)
    pipe.expire(key, ttl_seconds, nx=True)
    total: Any = pipe.execute()[0]
    return float(total)
