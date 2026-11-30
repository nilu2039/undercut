"""Local embeddings (fastembed, ONNX on CPU; no API key) for regulation chunks and decisions.

fastembed has incomplete type hints, so it is read through `Any` here only, like the PDF libs
in parsing/pdf.py. Vectors go to Postgres as pgvector text literals ("[0.1,0.2,...]").
"""

import logging
from functools import lru_cache
from typing import Any

import fastembed
from sqlalchemy import text

from undercut.db import get_engine

MODEL = "BAAI/bge-small-en-v1.5"  # 384 dimensions: models.EMBEDDING_DIM

log = logging.getLogger(__name__)


@lru_cache
def _model() -> Any:
    lib: Any = fastembed
    return lib.TextEmbedding(MODEL)  # downloads the model on first use (~130 MB)


def literal(vector: list[float]) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in vector) + "]"


def embed_query(question: str) -> list[float]:
    """bge models embed queries with an instruction prefix; fastembed's query_embed adds it."""
    return [float(x) for x in next(iter(_model().query_embed(question)))]


def embed_texts(texts: list[str]) -> list[list[float]]:
    return [[float(x) for x in v] for v in _model().embed(texts)]


# The model reads only the first 512 tokens (~2,000 chars of regulation English), so longer text is
# cut in SQL rather than tokenised in full and then dropped.
# shortcut: the tail of long articles (a few have 10k+ chars) is not embedded; chunk them if it matters.
MAX_CHARS = 2000
_SOURCES = {
    "regulation_chunks": "SELECT id, left(concat_ws(' ', article, title, text), :n) FROM regulation_chunks",
    "decisions": "SELECT id, left(concat_ws(' ', title, event, driver, team, decision_text,"
    " coalesce(reason_text, full_text)), :n) FROM decisions",
}


def embed_missing(batch: int = 32) -> dict[str, int]:
    """Embed every row whose embedding is NULL (new or re-ingested rows). Safe to re-run.

    Rows are sorted by length so each batch pads to a similar size, and every batch is committed
    on its own, so an interrupted run keeps its progress.
    """
    counts: dict[str, int] = {}
    for table, select in _SOURCES.items():
        with get_engine().connect() as conn:
            rows = conn.execute(text(f"{select} WHERE embedding IS NULL"), {"n": MAX_CHARS}).all()
        rows = sorted(rows, key=lambda r: len(r[1]))
        update = text(f"UPDATE {table} SET embedding = CAST(:e AS vector) WHERE id = :id")
        for i in range(0, len(rows), batch):
            chunk = rows[i : i + batch]
            vectors = embed_texts([str(r[1]) for r in chunk])
            with get_engine().begin() as conn:
                conn.execute(
                    update, [{"id": r[0], "e": literal(v)} for r, v in zip(chunk, vectors, strict=True)]
                )
            if (i // batch) % 20 == 0 or i + batch >= len(rows):
                log.info("%s: %d/%d", table, min(i + batch, len(rows)), len(rows))
        counts[table] = len(rows)
    return counts
