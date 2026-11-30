"""Answer a question from retrieved FIA documents, citing document refs and articles.

Hybrid search finds the top documents; each becomes a context block (decisions with their
extracted offence/penalty/outcome and reasons, regulation and guideline chunks with their text).
The model answers only from that context; citations it gives that are not in the context are
dropped (and logged), so every cited ref points at a real retrieved document.
"""

import logging
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from langchain_openai import ChatOpenAI
from pydantic import BaseModel, Field, SecretStr
from sqlalchemy import text

from undercut.config import get_settings
from undercut.db import get_engine
from undercut.search import Hit, search

MODEL = "gpt-5.4-mini"
K = 12  # documents given to the model
REASON_CHARS = 1500  # per decision; the extracted fields carry the essentials
CHUNK_CHARS = 2500  # per regulation/guideline chunk

log = logging.getLogger(__name__)


class Answer(BaseModel):
    answer: str = Field(description="The answer, citing documents inline as [ref].")
    cited_docs: list[str] = Field(description="Decision refs used, e.g. '2026/Las Vegas Grand Prix/64'.")
    cited_articles: list[str] = Field(description="Article refs used, e.g. 'B5.13.2', 'PG.61', 'DSG.G'.")


INSTRUCTIONS = """You answer questions about 2026 FIA Formula 1 stewards' decisions and regulations.

Use ONLY the documents below. Cite every fact inline with the document's ref in square brackets, e.g.
[2026/Las Vegas Grand Prix/64] or [B5.13.2]. Give penalties exactly (seconds, grid places, fine amounts,
penalty points). For precedent or consistency questions, list each relevant decision with its penalty,
then say plainly whether the penalties were consistent and why they might differ (session, severity,
outcome). If the documents don't answer the question, say so instead of guessing. Guidelines (refs
starting PG. or DSG.) are guidance, not regulations. Be concise."""

# Decision and chunk refs, built the same way as in search.py.
_DECISION_SQL = text("""
    SELECT season::text || '/' || event || '/' || doc_number AS ref, title, driver, team, session,
           offence_type, penalty_type, penalty_value, penalty_points, outcome, articles_cited,
           coalesce(decision_text, '') AS decision, coalesce(reason_text, full_text) AS reason
    FROM decisions WHERE season::text || '/' || event || '/' || doc_number = ANY(CAST(:refs AS text[]))
""")
_CHUNK_SQL = text("""
    SELECT ref, doc_type, title, text FROM (
        SELECT CASE WHEN doc_type = 'guideline' AND article NOT LIKE section || '.%'
                    THEN section || '.' || article ELSE article END AS ref, doc_type, title, text
        FROM regulation_chunks) c
    WHERE ref = ANY(CAST(:refs AS text[]))
""")


@dataclass
class Result:
    question: str
    answer: str
    cited_docs: list[str]
    cited_articles: list[str]
    hits: list[Hit]


def context(hits: list[Hit]) -> str:
    """One block per hit, in rank order."""
    refs = [h.ref for h in hits]
    with get_engine().connect() as conn:
        decisions = {r.ref: r for r in conn.execute(_DECISION_SQL, {"refs": refs})}
        chunks = {r.ref: r for r in conn.execute(_CHUNK_SQL, {"refs": refs})}
    blocks: list[str] = []
    for ref in refs:
        if d := decisions.get(ref):
            points = f", {d.penalty_points} penalty points" if d.penalty_points else ""
            blocks.append(
                f"[{ref}] DECISION: {d.title}\n"
                f"Driver: {d.driver or '-'} ({d.team or '-'}); session: {d.session or '-'}\n"
                f"Offence: {d.offence_type}; outcome: {d.outcome}; penalty: {d.penalty_type}"
                f" {d.penalty_value or ''}{points}\n"
                f"Articles cited: {', '.join(d.articles_cited or []) or '-'}\n"
                f"Decision: {d.decision}\nReasons: {d.reason[:REASON_CHARS]}"
            )
        elif c := chunks.get(ref):
            kind = "GUIDELINE" if c.doc_type == "guideline" else "REGULATION"
            blocks.append(f"[{ref}] {kind}: {c.title or ''}\n{c.text[:CHUNK_CHARS]}")
    return "\n\n---\n\n".join(blocks)


def keep_known(cited: list[str], known: set[str]) -> list[str]:
    """Citations that point at a retrieved document, in order, unique; the rest are logged."""
    unknown = [c for c in cited if c not in known]
    if unknown:
        log.warning("dropped citations not in the context: %s", unknown)
    return list(dict.fromkeys(c for c in cited if c in known))


@lru_cache
def llm() -> ChatOpenAI:
    key = get_settings().openai_api_key
    if not key:
        raise RuntimeError("answers need OPENAI_API_KEY in .env")
    return ChatOpenAI(model=MODEL, api_key=SecretStr(key))


def ask(question: str, k: int = K) -> Result:
    hits = search(question, k)
    model: Any = llm()  # langchain's with_structured_output is partially typed: read via Any, check below
    out: object = model.with_structured_output(Answer).invoke(
        [("system", INSTRUCTIONS), ("user", f"Documents:\n\n{context(hits)}\n\nQuestion: {question}")]
    )
    if not isinstance(out, Answer):
        raise TypeError(f"unexpected structured output: {type(out).__name__}")
    known = {h.ref for h in hits} | {a for h in hits for a in h.articles}  # incl. articles decisions cite
    return Result(
        question, out.answer, keep_known(out.cited_docs, known), keep_known(out.cited_articles, known), hits
    )
