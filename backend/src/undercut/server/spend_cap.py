"""Daily dollar cap on model calls for new /ask answers, shared by all clients.

Fails closed: if Redis is down the spend can't be checked, so /ask is refused (503).
shortcut: check-then-spend, so answers already in flight can overshoot the cap by a few cents;
use a reservation per request if the cap ever needs to be exact.
"""

import logging
from collections.abc import Generator
from contextlib import contextmanager
from datetime import UTC, datetime

from fastapi import HTTPException
from langchain_core.callbacks import get_usage_metadata_callback
from langchain_core.messages.ai import UsageMetadata

from undercut import db
from undercut.answer import PRICES, cost
from undercut.config import get_settings

log = logging.getLogger(__name__)

TTL_SECONDS = 2 * 24 * 3600  # keep yesterday's total around for a look after midnight


def key() -> str:
    return f"ask-spend:{datetime.now(UTC).date()}"  # resets at midnight UTC


def check() -> None:
    """Raise 503 when today's spend has reached the cap, or when Redis can't say what it is."""
    cap = get_settings().ask_daily_spend_cap_usd
    try:
        spent = float(db.cache_get(key()) or 0)
    except Exception:
        log.error("ask refused: Redis unavailable, so the daily spend cap can't be checked", exc_info=True)
        raise HTTPException(503, "new answers are unavailable right now; try again later") from None
    if spent >= cap:
        log.warning("ask refused: daily spend cap reached ($%.2f of $%.2f)", spent, cap)
        raise HTTPException(503, "today's budget for new answers is used up; try again after midnight UTC")


def dollars(usage: dict[str, UsageMetadata]) -> float:
    """Cost of the tokens per model; a model without a price is charged at the dearest known price."""
    total = 0.0
    for model, u in usage.items():
        price = cost(model, u["input_tokens"], u["output_tokens"])
        if price is None:
            log.warning("no price for %s: charged at the highest known price", model)
            price_in, price_out = max(PRICES.values())
            price = (u["input_tokens"] * price_in + u["output_tokens"] * price_out) / 1e6
        total += price
    return total


@contextmanager
def track() -> Generator[None]:
    """Add the cost of every model call made inside the block to today's total, even if the block fails."""
    with get_usage_metadata_callback() as usage:
        try:
            yield
        finally:
            spent = dollars(usage.usage_metadata)
            try:
                db.add_amount(key(), spent, TTL_SECONDS)
            except Exception:  # the answer is already paid for; don't fail the request over the bookkeeping
                log.error("spend of $%.4f not recorded: Redis unavailable", spent, exc_info=True)
