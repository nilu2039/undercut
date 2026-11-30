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
