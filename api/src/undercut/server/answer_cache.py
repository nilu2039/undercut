"""Redis cache for /ask answers. Fails open: if Redis is down, answers are just not cached."""

import hashlib
import logging

from undercut import db
from undercut.config import get_settings
from undercut.server.schemas import AskResponse

log = logging.getLogger(__name__)


def key(question: str) -> str:
    # Same question with different spacing or case shares an answer. Bump v1 when answers change shape.
    normalised = " ".join(question.lower().split())
    return "ask:v1:" + hashlib.sha256(normalised.encode()).hexdigest()


def get(question: str) -> AskResponse | None:
    try:
        hit = db.cache_get(key(question))
    except Exception:
        log.warning("answer cache skipped: Redis unavailable", exc_info=True)
        return None
    return AskResponse.model_validate_json(hit).model_copy(update={"cached": True}) if hit else None


def put(response: AskResponse) -> None:
    try:
        db.cache_set(key(response.question), response.model_dump_json(), get_settings().ask_cache_ttl_seconds)
    except Exception:
        log.warning("answer not cached: Redis unavailable", exc_info=True)
