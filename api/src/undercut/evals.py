"""Retrieval eval over evals/golden-set.jsonl: does search return the expected docs and articles?

Per question: recall@k for `expected_docs` (decision refs) and for `expected_articles` (an article
counts as found if a hit cites it or is it), and the reciprocal rank of the first hit that matches
either. Answer quality (`answer_points`) is not scored here.
"""

import json
import time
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


# --- extraction ---------------------------------------------------------------------------------

EXTRACTION_LABELS = API_ROOT / "evals" / "extraction-labels.jsonl"
EXTRACTION_FIELDS = ("offence_type", "penalty_type", "penalty_points", "outcome")  # penalty_value: by eye


def compare(label: dict[str, Any], got: dict[str, Any]) -> list[str]:
    """Fields where the extraction differs from the hand label."""
    return [f for f in EXTRACTION_FIELDS if label.get(f) != got.get(f)]


def run_extraction(path: Path = EXTRACTION_LABELS) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """(label, extraction) pairs; extracts afresh from the document, not from what is stored."""
    from sqlalchemy import select
    from sqlalchemy.orm import Session

    from undercut.db import get_engine
    from undercut.decisions.extract import extract
    from undercut.models import Decision

    labels = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    pairs: list[tuple[dict[str, Any], dict[str, Any]]] = []
    with Session(get_engine()) as session:
        for label in labels:
            d = session.scalars(select(Decision).where(Decision.ref == label["doc"])).one()
            pairs.append((label, extract(d.title, d.decision_text, d.full_text).model_dump()))
    return pairs


# --- answers ------------------------------------------------------------------------------------


@dataclass
class AnswerScore:
    id: str
    type: str
    doc_recall: float | None  # expected_docs the answer cites
    article_recall: float | None  # expected_articles the answer cites
    points: float | None  # answer_points the grader finds covered
    missed: list[str]  # answer_points not covered
    unsupported: list[str] | None  # statements the documents don't support; None = not checked
    seconds: float  # time to answer (scope + search + answer)


def citation_recall(
    item: dict[str, Any], cited_docs: list[str], cited_articles: list[str]
) -> tuple[float | None, float | None]:
    docs: list[str] = list(item.get("expected_docs") or [])
    articles: list[str] = list(item.get("expected_articles") or [])
    return (
        _recall(docs, lambda d: d in cited_docs),
        _recall(articles, lambda e: any(_covers(e, a) for a in cited_articles)),
    )


# $ per 1M tokens (input, output). shortcut: ignores the cached-input discount, so costs are an upper bound
PRICES = {"gpt-5.4-mini": (0.75, 4.50), "gpt-5.4": (2.50, 15.0), "gpt-5.5": (5.0, 30.0)}


def cost(model: str, input_tokens: int, output_tokens: int) -> float | None:
    """Dollar cost of the tokens; model names carry a date suffix, so match the longest known prefix."""
    known = [m for m in PRICES if model.startswith(m)]
    if not known:
        return None
    price_in, price_out = PRICES[max(known, key=len)]
    return (input_tokens * price_in + output_tokens * price_out) / 1e6


def grader_llm() -> Any:
    from undercut.answer import llm
    from undercut.config import get_settings

    return llm(get_settings().grader_model)


GRADER = """You grade an answer about FIA Formula 1 stewards' decisions against expected points.
For each numbered point, say whether the answer states it (same facts; wording may differ; a point
is not covered if the answer contradicts it or only hints at it). Return one boolean per point, in order."""


def grade_points(answer: str, points: list[str]) -> list[bool]:
    from pydantic import BaseModel

    class Grade(BaseModel):
        covered: list[bool]

    numbered = "\n".join(f"{i}. {p}" for i, p in enumerate(points, 1))
    model: Any = (
        grader_llm()
    )  # langchain's with_structured_output is partially typed: read via Any, check below
    out: object = model.with_structured_output(Grade).invoke(
        [("system", GRADER), ("user", f"Expected points:\n{numbered}\n\nAnswer:\n{answer}")]
    )
    if not isinstance(out, Grade) or len(out.covered) != len(points):
        raise ValueError(f"grader returned {out!r} for {len(points)} points")
    return out.covered


CHECKER = """You check an answer about FIA Formula 1 stewards' decisions against the documents it was
written from. Split the answer into its factual claims (who, which event and session, offence, penalty,
amount, count, article, outcome, what a rule says) and give each a verdict:
- supported: the documents state it, or it follows directly from them;
- judgment: a summary, trend, opinion or explanation drawn from the documents ("broadly consistent",
  "race cases were harsher", why penalties differ), or a statement that the documents don't cover
  something or what the answerer can't say;
- unsupported: a fact the documents don't state (a driver, decision, penalty or detail not in them);
- contradicted: the documents say otherwise (a wrong number, session or article).
Counts and "only"/"all"/"every" statements are facts, not judgments: check them against every document,
including the MATCHING DECISIONS table. Skip [ref] citation markers and opening words like "Yes.".
Text that is clearly not part of an answer (notes to itself) is unsupported.
"""


def unsupported_claims(answer: str, context: str) -> list[str]:
    """Claims in the answer the documents don't support or contradict, each with the reason."""
    from typing import Literal

    from pydantic import BaseModel

    from undercut.answer import GLOSSARY

    class Claim(BaseModel):
        claim: str
        verdict: Literal["supported", "judgment", "unsupported", "contradicted"]
        reason: str

    class Check(BaseModel):
        claims: list[Claim]

    model: Any = (
        grader_llm()
    )  # langchain's with_structured_output is partially typed: read via Any, check below
    out: object = model.with_structured_output(Check).invoke(
        [("system", CHECKER + GLOSSARY), ("user", f"Documents:\n\n{context}\n\nAnswer:\n{answer}")]
    )
    if not isinstance(out, Check):
        raise ValueError(f"checker returned {out!r}")
    return [
        f"{c.verdict}: {c.claim} ({c.reason})"
        for c in out.claims
        if c.verdict in ("unsupported", "contradicted")
    ]


def run_answers(
    only: set[str] | None = None, claims: bool = False, path: Path = GOLDEN_SET
) -> list[AnswerScore]:
    """Answer the golden questions (only those whose id or type is in `only`, if given) and score them.
    The claims check doubles the grading calls, so it runs only when asked."""
    from undercut.answer import ask

    items = [json.loads(line) for line in path.read_text().splitlines() if line.strip()]
    if only:
        items = [i for i in items if i["id"] in only or i.get("type") in only]
    scores: list[AnswerScore] = []
    for item in items:
        start = time.perf_counter()
        result = ask(item["question"])
        seconds = time.perf_counter() - start
        points: list[str] = list(item.get("answer_points") or [])
        covered = grade_points(result.answer, points) if points else []
        doc, art = citation_recall(item, result.cited_docs, result.cited_articles)
        scores.append(
            AnswerScore(
                id=str(item["id"]),
                type=str(item.get("type", "")),
                doc_recall=doc,
                article_recall=art,
                points=sum(covered) / len(covered) if covered else None,
                missed=[p for p, ok in zip(points, covered, strict=True) if not ok],
                unsupported=unsupported_claims(result.answer, result.context) if claims else None,
                seconds=seconds,
            )
        )
    return scores
