"""Answer a question from retrieved FIA documents, citing document refs and articles.

Hybrid search finds the top documents; each becomes a context block (decisions with their
extracted offence/penalty/outcome and reasons, regulation and guideline chunks with their text).
For questions across decisions (precedent, consistency, "who got..."), a first small call maps the
question to offence categories and events, and every matching decision is added as a table from
SQL, so the answer does not depend on all of them ranking in the top K.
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
from undercut.decisions.extract import OffenceType
from undercut.decisions.header import citations
from undercut.search import Hit, search

MODEL = "gpt-5.4-mini"
K = 12  # documents given to the model
REASON_CHARS = 1500  # per decision; the extracted fields carry the essentials
CHUNK_CHARS = 2500  # per regulation/guideline chunk
MAX_TABLE_ROWS = 60  # matching decisions listed; track_limits alone has ~110

log = logging.getLogger(__name__)


class Answer(BaseModel):
    answer: str = Field(description="The answer, citing documents inline as [ref].")
    cited_docs: list[str] = Field(description="Decision refs used, e.g. '2026/Las Vegas Grand Prix/64'.")
    cited_articles: list[str] = Field(description="Article refs used, e.g. 'B5.13.2', 'PG.61', 'DSG.G'.")


class Scope(BaseModel):
    offence_types: list[OffenceType] = Field(
        description="Offence categories the question asks about across several decisions (precedent, "
        "consistency, 'who got...', 'how many', 'has anyone'). Empty for one specific incident or a rule."
    )
    events: list[str] = Field(description="Events from the list the question is limited to; empty = season.")


SCOPE_PROMPT = """Map a question about 2026 FIA Formula 1 stewards' decisions to filters.
offence_types: only when the question asks about a kind of offence across decisions. Examples:
"unsafe releases this season" -> unsafe_release; "skipped press duties" -> media_commitments;
"dawdling behind the safety car" -> safety_car_vsc; "extra engine parts" -> power_unit;
"behaviour or attitude" -> misconduct; "cutting a corner to keep a place" -> leaving_track_advantage.
events: names exactly as in this list (Brazil = São Paulo Grand Prix, Zandvoort = Dutch Grand Prix,
Vegas = Las Vegas Grand Prix): {events}"""

INSTRUCTIONS = """You answer questions about 2026 FIA Formula 1 stewards' decisions and regulations.

Use ONLY the documents below. Cite every fact inline with the document's ref in square brackets, e.g.
[2026/Las Vegas Grand Prix/64] or [B5.13.2]. Give penalties exactly (seconds, grid places, fine amounts,
penalty points). For precedent or consistency questions, list each relevant decision with its penalty,
then say plainly whether the penalties were consistent and why they might differ (session, severity,
outcome). If the documents don't answer the question, say so instead of guessing. Guidelines (refs
starting PG. or DSG.) are guidance, not regulations. A MATCHING DECISIONS table, when present, lists
every 2026 decision of the asked-about kind: use it for counts and consistency. Be concise."""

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


_EVENTS_SQL = text("SELECT DISTINCT event FROM decisions ORDER BY event")
_MATCHING_SQL = text("""
    SELECT season::text || '/' || event || '/' || doc_number AS ref, event, title, driver, session,
           offence_type, penalty_type, penalty_value, penalty_points, outcome
    FROM decisions
    WHERE offence_type = ANY(CAST(:types AS text[]))
      AND (cardinality(CAST(:events AS text[])) = 0 OR event = ANY(CAST(:events AS text[])))
    ORDER BY date NULLS LAST, event, doc_number
    LIMIT :n
""")


@dataclass
class Result:
    question: str
    answer: str
    cited_docs: list[str]
    cited_articles: list[str]
    hits: list[Hit]
    scope: Scope


def _structured(schema: type[BaseModel], system: str, user: str) -> object:
    model: Any = llm()  # langchain's with_structured_output is partially typed: read via Any, check after
    return model.with_structured_output(schema).invoke([("system", system), ("user", user)])


def scope(question: str) -> Scope:
    with get_engine().connect() as conn:
        events = [str(e) for e in conn.execute(_EVENTS_SQL).scalars()]
    out = _structured(Scope, SCOPE_PROMPT.format(events="; ".join(events)), question)
    if not isinstance(out, Scope):
        raise TypeError(f"unexpected structured output: {type(out).__name__}")
    out.events = [e for e in out.events if e in events]  # drop names the model made up
    return out


def matching(s: Scope) -> list[Any]:
    """Every decision of the scoped offence types (and events), oldest first."""
    if not s.offence_types:
        return []
    params = {"types": list(s.offence_types), "events": s.events, "n": MAX_TABLE_ROWS}
    with get_engine().connect() as conn:
        return list(conn.execute(_MATCHING_SQL, params))


def table(rows: list[Any]) -> str:
    lines = [
        f"[{r.ref}] {r.title} | driver: {r.driver or '-'} | session: {r.session or '-'} | outcome: {r.outcome}"
        f" | penalty: {r.penalty_type} {r.penalty_value or ''}"
        + (f" | {r.penalty_points} penalty points" if r.penalty_points else "")
        for r in rows
    ]
    note = f" (first {MAX_TABLE_ROWS} only)" if len(rows) == MAX_TABLE_ROWS else ""
    return f"MATCHING DECISIONS{note}:\n" + "\n".join(lines)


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


def normalise_citation(cited: str) -> str:
    """Article citations in our stored form: "B5.13.2(b)" / "B5.13.2a." -> "B5.13.2b" / "B5.13.2a"."""
    parsed = citations(cited)
    return parsed[0] if len(parsed) == 1 else cited.strip().rstrip(".")


def keep_known(cited: list[str], known: set[str]) -> list[str]:
    """Citations (normalised) that point at a document in the context, in order, unique.

    A lettered item counts when its article was given ("B5.13.2b" when "B5.13.2" is known).
    The rest are logged and dropped.
    """
    kept: list[str] = []
    for c in map(normalise_citation, cited):
        if c in known or (c[-1:].islower() and c[:-1] in known):
            kept.append(c)
        else:
            log.warning("dropped citation not in the context: %s", c)
    return list(dict.fromkeys(kept))


@lru_cache
def llm() -> ChatOpenAI:
    key = get_settings().openai_api_key
    if not key:
        raise RuntimeError("answers need OPENAI_API_KEY in .env")
    return ChatOpenAI(model=MODEL, api_key=SecretStr(key))


def ask(question: str, k: int = K) -> Result:
    s = scope(question)
    rows = matching(s)
    hits = search(question, k)
    docs = context(hits)
    if rows:
        docs = f"{table(rows)}\n\n---\n\n{docs}"
    out = _structured(Answer, INSTRUCTIONS, f"Documents:\n\n{docs}\n\nQuestion: {question}")
    if not isinstance(out, Answer):
        raise TypeError(f"unexpected structured output: {type(out).__name__}")
    # known refs: retrieved docs, the articles retrieved decisions cite, and the matching-decision rows
    known = {h.ref for h in hits} | {a for h in hits for a in h.articles} | {str(r.ref) for r in rows}
    return Result(
        question, out.answer, keep_known(out.cited_docs, known), keep_known(out.cited_articles, known), hits, s
    )
