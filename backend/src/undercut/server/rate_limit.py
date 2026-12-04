"""Fixed-window limit on uncached /ask questions per client IP. Fails open if Redis is down."""

import logging
import time

from fastapi import HTTPException, Request

from undercut import db
from undercut.config import get_settings

log = logging.getLogger(__name__)

WINDOW_SECONDS = 3600


def enforce(request: Request) -> None:
    """Count this request for the caller's IP; raise 429 once the hourly limit is passed."""
    limit = get_settings().ask_limit_per_hour
    client = request.client.host if request.client else "unknown"
    try:
        count = db.count_hit(f"ask-limit:{client}:{int(time.time()) // WINDOW_SECONDS}", WINDOW_SECONDS)
    except Exception:  # Redis down: don't block local use
        log.warning("rate limit skipped: Redis unavailable", exc_info=True)
        return
    if count > limit:
        raise HTTPException(429, f"limit of {limit} new questions per hour reached")
