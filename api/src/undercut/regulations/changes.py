"""Regulation changes, from two independent sources.

1. Pink marks (`source="pink_marks"`). Each FIA issue prints inserted text in pink and
   deleted text in pink with a strikethrough. That gives changes with a single issue on disk:
   - the article ID itself is pink           -> `added`
   - every word of the article is struck     -> `removed` (struck text in `old_text`)
   - otherwise pink or struck text present   -> `modified`; pink fragments in `added_text`,
     struck fragments in `removed_text`
   What it cannot give: the complete old wording of a modified article.

2. Issue diff (`source="issue_diff"`). With two issues of the same section on disk, compare
   articles by ID: present only in the new issue -> added, only in the old -> removed,
   different normalised text -> modified, with both old and new text.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from datetime import date

from undercut.regulations.splitter import Chunk

DIFF_KINDS = {"article", "appendix"}  # items repeat their article's text


@dataclass
class ChangeRow:
    section: str
    article: str
    from_issue: int | None
    to_issue: int
    change_type: str  # added | removed | modified
    source: str  # pink_marks | issue_diff
    old_text: str | None
    new_text: str | None
    added_text: str | None
    removed_text: str | None
    effective_date: date | None


def normalise(text: str) -> str:
    """Compare text, not layout: unify quotes/dashes/whitespace so reflow is not a change."""
    t = unicodedata.normalize("NFKC", text)
    t = t.translate(str.maketrans({"“": '"', "”": '"', "‘": "'", "’": "'", "–": "-", "—": "-"}))
    t = re.sub(r"(\w)-\s+(\w)", r"\1\2", t)  # hyphenated line breaks
    return re.sub(r"\s+", " ", t).strip().lower()


def changes_from_marks(
    chunks: list[Chunk], section: str, issue: int, issue_date: date | None
) -> list[ChangeRow]:
    rows: list[ChangeRow] = []
    for c in chunks:
        if c.kind not in DIFF_KINDS | {"removed"} or not (c.pink or c.deleted or c.id_is_pink):
            continue
        if c.kind == "removed":
            change_type = "removed"
        else:
            change_type = "added" if c.id_is_pink else "modified"
        rows.append(
            ChangeRow(
                section=section,
                article=c.article,
                from_issue=issue - 1 if issue > 1 else None,
                to_issue=issue,
                change_type=change_type,
                source="pink_marks",
                old_text=c.deleted if change_type == "removed" else None,
                new_text=c.text or None,
                added_text=c.pink or None,
                removed_text=c.deleted or None,
                effective_date=issue_date,
            )
        )
    return rows


def diff_issues(
    old: list[Chunk],
    new: list[Chunk],
    section: str,
    from_issue: int,
    to_issue: int,
    effective_date: date | None,
) -> list[ChangeRow]:
    before = {c.article: c for c in old if c.kind in DIFF_KINDS}
    after = {c.article: c for c in new if c.kind in DIFF_KINDS}

    def row(article: str, change_type: str, o: Chunk | None, n: Chunk | None) -> ChangeRow:
        return ChangeRow(
            section=section,
            article=article,
            from_issue=from_issue,
            to_issue=to_issue,
            change_type=change_type,
            source="issue_diff",
            old_text=o.text if o else None,
            new_text=n.text if n else None,
            added_text=None,
            removed_text=None,
            effective_date=effective_date,
        )

    rows: list[ChangeRow] = []
    for article in sorted(before.keys() | after.keys()):
        o, n = before.get(article), after.get(article)
        if o is None:
            rows.append(row(article, "added", None, n))
        elif n is None:
            rows.append(row(article, "removed", o, None))
        elif normalise(o.text) != normalise(n.text):
            rows.append(row(article, "modified", o, n))
    return rows
