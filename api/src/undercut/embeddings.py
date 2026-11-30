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
from sqlalchemy import text

from undercut.config import get_settings
from undercut.db import get_engine
from undercut.models import EMBEDDING_DIM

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
    return "[" + ",".join(f"{x:.6f}" for x in vector) + "]"


_SOURCES = {
    "regulation_chunks": "SELECT id, left(concat_ws(' ', article, title, text), :n) FROM regulation_chunks",
    "decisions": "SELECT id, left(concat_ws(' ', title, event, driver, team, decision_text,"
    " coalesce(reason_text, full_text)), :n) FROM decisions",
}


def embed_missing(everything: bool = False) -> dict[str, int]:
    """Embed every row whose embedding is NULL (new or re-ingested rows). Safe to re-run.

    `everything` clears all embeddings first (after changing MODEL). Each batch is committed on
    its own, so an interrupted run keeps its progress.
    """
    counts: dict[str, int] = {}
    for table, select in _SOURCES.items():
        with get_engine().begin() as conn:
            if everything:
                conn.execute(text(f"UPDATE {table} SET embedding = NULL"))
            rows = conn.execute(text(f"{select} WHERE embedding IS NULL"), {"n": MAX_CHARS}).all()
        update = text(f"UPDATE {table} SET embedding = CAST(:e AS vector) WHERE id = :id")
        for i in range(0, len(rows), BATCH):
            chunk = rows[i : i + BATCH]
            vectors = embed_texts([str(r[1]) for r in chunk])
            with get_engine().begin() as conn:
                conn.execute(
                    update, [{"id": r[0], "e": literal(v)} for r, v in zip(chunk, vectors, strict=True)]
                )
            if (i // BATCH) % 10 == 0 or i + BATCH >= len(rows):
                log.info("%s: %d/%d", table, min(i + BATCH, len(rows)), len(rows))
        counts[table] = len(rows)
    return counts
