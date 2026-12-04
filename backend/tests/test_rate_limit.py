"""The token-bucket script against the local Redis (skipped when Redis isn't running)."""

import time
import uuid

import pytest

from undercut import db
from undercut.config import get_settings

if not db.redis_ping(get_settings().redis_url):
    pytest.skip("Redis not running", allow_module_level=True)


def test_burst_then_refill() -> None:
    key = f"test-bucket:{uuid.uuid4()}"
    assert [db.take_token(key, 3, 10.0) for _ in range(4)][:3] == [True, True, True]  # 4th may get a refill
    taken = sum(db.take_token(key, 3, 10.0) for _ in range(10))
    assert taken <= 1  # empty: at most what refilled in the few ms since
    time.sleep(0.25)  # 10 tokens/s: about 2 back
    assert db.take_token(key, 3, 10.0)


def test_never_more_than_capacity() -> None:
    key = f"test-bucket:{uuid.uuid4()}"
    db.take_token(key, 2, 20.0)
    time.sleep(0.5)  # would refill 10, capped at 2
    assert sum(db.take_token(key, 2, 20.0) for _ in range(5)) == 2
