"""Retrieval eval over evals/golden-set.jsonl: does search return the expected docs and articles?

Per question: recall@k for `expected_docs` (decision refs) and for `expected_articles` (an article
counts as found if a hit cites it or is it), and the reciprocal rank of the first hit that matches
either. Answer quality (`answer_points`) is not scored here.
"""

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from undercut.config import API_ROOT
from undercut.search import Hit, search

GOLDEN_SET = API_ROOT / "evals" / "golden-set.jsonl"


@dataclass
class Score:
    id: str
    type: str
    doc_recall: float | None  # None when the question expects no docs
    article_recall: float | None
    rr: float  # reciprocal rank of the first relevant hit, 0 if none


def _covers(expected: str, article: str) -> bool:
    """An article chunk covers its lettered items: hit "B1.6.3" counts for expected "B1.6.3a"."""
    return expected == article or (expected[-1].islower() and expected[:-1] == article)


def _recall(expected: list[str], found: Callable[[str], bool]) -> float | None:
    return sum(map(found, expected)) / len(expected) if expected else None


def score(item: dict[str, Any], hits: list[Hit]) -> Score:
    docs: list[str] = list(item.get("expected_docs") or [])
    articles: list[str] = list(item.get("expected_articles") or [])

    def relevant(hit: Hit) -> bool:
        return hit.ref in docs or any(_covers(e, a) for e in articles for a in hit.articles)

    rank = next((i for i, hit in enumerate(hits, 1) if relevant(hit)), None)
    return Score(
        id=str(item["id"]),
        type=str(item.get("type", "")),
        doc_recall=_recall(docs, lambda d: any(h.ref == d for h in hits)),
        article_recall=_recall(articles, lambda e: any(_covers(e, a) for h in hits for a in h.articles)),
        rr=1 / rank if rank else 0.0,
    )


def run(k: int = 10, mode: str = "hybrid", path: Path = GOLDEN_SET) -> list[Score]:
    items = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    return [score(item, search(item["question"], k, mode)) for item in items]


def mean(values: list[float | None]) -> float | None:
    present = [v for v in values if v is not None]
    return sum(present) / len(present) if present else None
