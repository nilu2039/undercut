"""Token-bucket limit on uncached /ask questions per client IP. Fails open if Redis is down."""

import logging

from fastapi import HTTPException, Request

from undercut import db
from undercut.config import get_settings

log = logging.getLogger(__name__)


def enforce(request: Request) -> None:
    """Take a token from the caller's IP bucket; raise 429 when it is empty."""
    settings = get_settings()
    burst, per_hour = settings.ask_burst, settings.ask_limit_per_hour
    client = request.client.host if request.client else "unknown"
    try:
        allowed = db.take_token(f"ask-bucket:{client}", burst, per_hour / 3600)
    except Exception:  # Redis down: don't block local use
        log.warning("rate limit skipped: Redis unavailable", exc_info=True)
        return
    if not allowed:
        detail = f"limit reached: {burst} new questions at once, then {per_hour} per hour"
        detail += "; try again in a few minutes"
        raise HTTPException(429, detail)
