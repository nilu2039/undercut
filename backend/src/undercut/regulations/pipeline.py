"""Load regulations and guidelines into Postgres: PDF -> lines -> chunks -> rows.

Safe to re-run: rows are replaced per (doc_type, section, issue) for chunks and per
(section, to_issue, source) for changes, inside one transaction per document.
"""

from __future__ import annotations

import logging
from collections import defaultdict
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import Any

from sqlalchemy import delete, insert
from sqlalchemy.orm import Session

from undercut.config import Settings, get_settings
from undercut.db import get_engine
from undercut.models import RegulationChange, RegulationChunk
from undercut.regulations.changes import ChangeRow, changes_from_marks, diff_issues
from undercut.regulations.extract import extract
from undercut.regulations.guidelines import driving_standards, penalty_guidelines
from undercut.regulations.splitter import Chunk, split

log = logging.getLogger(__name__)


@dataclass
class Loaded:
    doc_type: str
    section: str
    issue: int
    issue_date: date | None
    source_pdf: str
    chunks: list[Chunk]


def _chunk_rows(doc: Loaded) -> list[dict[str, Any]]:
    return [
        {
            "doc_type": doc.doc_type,
            "section": doc.section,
            "article": c.article,
            "parent_article": c.parent_article,
            "kind": c.kind,
            "part": c.part,
            "title": c.title,
            "text": c.text,
            "pages": c.pages,
            "issue": doc.issue,
            "issue_date": doc.issue_date,
            "source_pdf": doc.source_pdf,
        }
        for c in doc.chunks
        if c.kind != "removed"  # deleted articles live only in regulation_changes
    ]


def _change_rows(rows: list[ChangeRow]) -> list[dict[str, Any]]:
    return [
        {
            "section": r.section,
            "article": r.article,
            "from_issue": r.from_issue,
            "to_issue": r.to_issue,
            "change_type": r.change_type,
            "source": r.source,
            "old_text": r.old_text,
            "new_text": r.new_text,
            "added_text": r.added_text,
            "removed_text": r.removed_text,
            "effective_date": r.effective_date,
        }
        for r in rows
    ]


def _replace_chunks(session: Session, doc: Loaded) -> None:
    session.execute(
        delete(RegulationChunk).where(
            RegulationChunk.doc_type == doc.doc_type,
            RegulationChunk.section == doc.section,
            RegulationChunk.issue == doc.issue,
        )
    )
    if rows := _chunk_rows(doc):
        session.execute(insert(RegulationChunk), rows)


def _replace_changes(session: Session, section: str, to_issue: int, source: str, rows: list[ChangeRow]) -> None:
    session.execute(
        delete(RegulationChange).where(
            RegulationChange.section == section,
            RegulationChange.to_issue == to_issue,
            RegulationChange.source == source,
        )
    )
    if rows:
        session.execute(insert(RegulationChange), _change_rows(rows))


def load_regulation(path: Path, settings: Settings) -> Loaded:
    ex = extract(path)
    if ex.info.issue is None:
        raise ValueError(f"no issue number found in {path.name}")
    return Loaded(
        doc_type="regulation",
        section=ex.section,
        issue=ex.info.issue,
        issue_date=ex.info.issue_date,
        source_pdf=str(path.relative_to(settings.data_dir)),
        chunks=split(ex.lines),
    )


def load_guideline(path: Path, settings: Settings) -> Loaded | None:
    name = path.name.lower()
    if "driving_standards" in name:
        g = driving_standards(path)
    elif "penalty_guidelines" in name:
        g = penalty_guidelines(path)
    else:
        log.warning("unknown guideline PDF, skipped: %s", path.name)
        return None
    return Loaded(
        "guideline", g.section, g.issue, g.issue_date, str(path.relative_to(settings.data_dir)), g.chunks
    )


def ingest(season: int = 2026, settings: Settings | None = None) -> dict[str, int]:
    settings = settings or get_settings()
    reg_pdfs = sorted((settings.raw_dir / "regulations" / str(season)).glob("*.pdf"))
    guide_pdfs = sorted((settings.raw_dir / "guidelines").glob("*.pdf"))
    counts: dict[str, int] = defaultdict(int)
    by_section: dict[str, list[Loaded]] = defaultdict(list)

    with Session(get_engine()) as session:
        for path in reg_pdfs:
            doc = load_regulation(path, settings)
            marks = changes_from_marks(doc.chunks, doc.section, doc.issue, doc.issue_date)
            with session.begin():
                _replace_chunks(session, doc)
                _replace_changes(session, doc.section, doc.issue, "pink_marks", marks)
            by_section[doc.section].append(doc)
            counts["regulation_chunks"] += len(doc.chunks)
            counts["changes_pink_marks"] += len(marks)
            log.info(
                "Section %s issue %d: %d chunks, %d pink-marked changes",
                doc.section,
                doc.issue,
                len(doc.chunks),
                len(marks),
            )

        # With several issues of a section on disk, diff each issue against the previous one.
        for section, docs in by_section.items():
            docs.sort(key=lambda d: d.issue)
            for old, new in zip(docs, docs[1:], strict=False):
                diff = diff_issues(old.chunks, new.chunks, section, old.issue, new.issue, new.issue_date)
                with session.begin():
                    _replace_changes(session, section, new.issue, "issue_diff", diff)
                counts["changes_issue_diff"] += len(diff)
                log.info("Section %s issue %d -> %d: %d changes", section, old.issue, new.issue, len(diff))

        for path in guide_pdfs:
            doc = load_guideline(path, settings)
            if doc is None:
                continue
            with session.begin():
                _replace_chunks(session, doc)
            counts["guideline_chunks"] += len(doc.chunks)
            log.info("Guideline %s v%d: %d chunks", doc.section, doc.issue, len(doc.chunks))
    return dict(counts)
