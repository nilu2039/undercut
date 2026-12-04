"""OpenAI embeddings (`text-embedding-3-small`) for regulation chunks and decisions.

Asked for 384 dimensions (the API's `dimensions` parameter) instead of the native 1536: in the
eval, hybrid search scored slightly better at 384, and the vectors are 4x smaller.

Needs OPENAI_API_KEY in .env. Vectors go to Postgres as pgvector text literals ("[0.1,0.2,...]").
Changing MODEL means re-embedding everything (`undercut embed --all`): vectors from different
models are not comparable, and nothing checks that the stored ones match.
"""

import logging
from functools import lru_cache

from openai import OpenAI
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from undercut.config import get_settings
from undercut.db import get_engine
from undercut.models import EMBEDDING_DIM, Decision, RegulationChunk

MODEL = "text-embedding-3-small"  # vectors sized by models.EMBEDDING_DIM
# The model reads 8,191 tokens; 24,000 chars stays under that. Cut in SQL, not by the API (which errors).
MAX_CHARS = 24000
BATCH = 128

log = logging.getLogger(__name__)


@lru_cache
def _client() -> OpenAI:
    key = get_settings().openai_api_key
    if not key:
        raise RuntimeError("embeddings need OPENAI_API_KEY in .env")
    return OpenAI(api_key=key)


def embed_texts(texts: list[str]) -> list[list[float]]:
    resp = _client().embeddings.create(model=MODEL, input=texts, dimensions=EMBEDDING_DIM)
    return [d.embedding for d in sorted(resp.data, key=lambda d: d.index)]


def embed_query(question: str) -> list[float]:
    return embed_texts([question])[0]


def literal(vector: list[float]) -> str:
    """pgvector text form, for the raw vector-search SQL in search.py (the ORM binds lists itself)."""
    return "[" + ",".join(f"{x:.6f}" for x in vector) + "]"


def chunk_text(c: RegulationChunk) -> str:
    return " ".join(filter(None, [c.article, c.title, c.text]))[:MAX_CHARS]


def decision_text(d: Decision) -> str:
    parts = [d.title, d.event, d.driver, d.team, d.decision_text, d.reason_text or d.full_text]
    return " ".join(filter(None, parts))[:MAX_CHARS]


def _store(model: type[Decision] | type[RegulationChunk], rows: list[tuple[int, str]]) -> None:
    """Embed (id, text) rows in batches; each batch is committed on its own (ORM bulk update by id)."""
    for i in range(0, len(rows), BATCH):
        batch = rows[i : i + BATCH]
        vectors = embed_texts([text for _, text in batch])
        with Session(get_engine()) as session:
            session.execute(
                update(model), [{"id": id_, "embedding": v} for (id_, _), v in zip(batch, vectors, strict=True)]
            )
            session.commit()
        if (i // BATCH) % 10 == 0 or i + BATCH >= len(rows):
            log.info("%s: %d/%d", model.__tablename__, min(i + BATCH, len(rows)), len(rows))


def embed_missing(everything: bool = False) -> dict[str, int]:
    """Embed every row whose embedding is NULL (new or re-ingested rows). Safe to re-run.

    `everything` clears all embeddings first (after changing MODEL). An interrupted run keeps the
    batches it finished.
    """
    with Session(get_engine()) as session:
        if everything:
            session.execute(update(RegulationChunk).values(embedding=None))
            session.execute(update(Decision).values(embedding=None))
            session.commit()
        chunks = [
            (c.id, chunk_text(c))
            for c in session.scalars(select(RegulationChunk).where(RegulationChunk.embedding.is_(None)))
        ]
        decisions = [
            (d.id, decision_text(d))
            for d in session.scalars(select(Decision).where(Decision.embedding.is_(None)))
        ]
    _store(RegulationChunk, chunks)
    _store(Decision, decisions)
    return {"regulation_chunks": len(chunks), "decisions": len(decisions)}
