"""Load downloaded stewards' documents into the `decisions` table.

Reads the scraper's manifest, keeps only real decisions (`header.is_decision`), and replaces
rows by source URL, so re-runs are safe. Driver, offence and penalty fields stay empty: they
come from LLM extraction in a later step.
"""

from __future__ import annotations

import json
import logging
from datetime import datetime
from typing import Any

from sqlalchemy import delete, insert, or_
from sqlalchemy.orm import Session

from undercut.config import Settings, get_settings
from undercut.db import get_engine
from undercut.decisions.header import citations, is_decision, parse_body, parse_header
from undercut.models import Decision
from undercut.parsing.pdf import open_pdf, page_text, pages, to_markdown

log = logging.getLogger(__name__)


def _row(entry: dict[str, Any], settings: Settings) -> dict[str, Any] | None:
    path = settings.decisions_dir / entry["filename"]
    with open_pdf(path) as doc:
        text = "\n".join(page_text(p) for p in pages(doc))
    header, body = parse_header(text), parse_body(text)
    if header is None or not is_decision(header, body, entry["title"]):
        return None
    cited = citations("\n".join(filter(None, [body.infringement, body.decision, body.reason])))
    return {
        "season": entry["season"],
        "doc_number": header.doc_number or entry["doc_number"],
        "event": entry["event"],
        "session": body.session,
        "driver": body.driver,
        "car_number": body.car_number,
        "team": body.team,
        "date": header.date,
        "time": header.time,
        "addressed_to": header.to or None,
        "title": header.title or entry["title"],
        "articles_cited": cited or None,
        "decision_text": body.decision,
        "reason_text": body.reason,
        "full_text": to_markdown(path),
        "source_url": entry["url"],
        "source_pdf": str(path.relative_to(settings.data_dir)),
        "fetched_at": datetime.fromisoformat(entry["fetched_at"]),
    }


def ingest(season: int = 2026, settings: Settings | None = None) -> dict[str, int]:
    settings = settings or get_settings()
    manifest = settings.decisions_dir / "manifest.jsonl"
    entries = [json.loads(line) for line in manifest.read_text().splitlines() if line.strip()]
    entries = [e for e in entries if e["season"] == season]

    rows = [r for e in entries if (r := _row(e, settings)) is not None]
    with Session(get_engine()) as session, session.begin():
        for r in rows:
            # A reissued document keeps its number under a new URL: replace either match.
            session.execute(
                delete(Decision).where(
                    or_(
                        Decision.source_url == r["source_url"],
                        (Decision.season == r["season"])
                        & (Decision.event == r["event"])
                        & (Decision.doc_number == r["doc_number"]),
                    )
                )
            )
        if rows:
            session.execute(insert(Decision), rows)
    log.info("season %d: %d documents, %d decisions", season, len(entries), len(rows))
    return {"documents": len(entries), "decisions": len(rows)}
