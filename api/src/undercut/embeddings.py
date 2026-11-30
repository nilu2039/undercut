"""Embeddings for regulation chunks and decisions: local (default) or OpenAI.

- `local`: fastembed `BAAI/bge-small-en-v1.5`, ONNX on CPU, no API key. Reads 512 tokens.
- `openai`: `text-embedding-3-small` shortened to the same 384 dimensions (its `dimensions`
  parameter), so both fit `models.EMBEDDING_DIM`. Reads 8,191 tokens. Needs OPENAI_API_KEY.

Pick with EMBEDDING_PROVIDER in .env. Vectors from different providers are not comparable:
after switching, re-embed everything (`undercut embed --all`) before searching.
fastembed has incomplete type hints, so it is read through `Any` here only, like the PDF libs
in parsing/pdf.py. Vectors go to Postgres as pgvector text literals ("[0.1,0.2,...]").
"""

import logging
from functools import lru_cache
from typing import Any

import fastembed
from openai import OpenAI
from sqlalchemy import text

from undercut.config import get_settings
from undercut.db import get_engine
from undercut.models import EMBEDDING_DIM

LOCAL_MODEL = "BAAI/bge-small-en-v1.5"
OPENAI_MODEL = "text-embedding-3-small"
PROVIDERS = ("local", "openai")

# Text is cut in SQL to what the model reads, rather than sent in full and dropped there:
# bge reads 512 tokens (~2,000 chars of regulation English); OpenAI 8,191 (24,000 chars is safe).
# shortcut: with `local`, the tails of long appendices and decision reasons are not embedded.
MAX_CHARS = {"local": 2000, "openai": 24000}
BATCH = {"local": 32, "openai": 128}

log = logging.getLogger(__name__)


def provider() -> str:
    name = get_settings().embedding_provider
    if name not in PROVIDERS:
        raise ValueError(f"EMBEDDING_PROVIDER must be one of {PROVIDERS}, not {name!r}")
    return name


@lru_cache
def _local() -> Any:
    lib: Any = fastembed
    return lib.TextEmbedding(LOCAL_MODEL)  # downloads the model on first use (~130 MB)


@lru_cache
def _openai() -> OpenAI:
    key = get_settings().openai_api_key
    if not key:
        raise RuntimeError("EMBEDDING_PROVIDER=openai needs OPENAI_API_KEY in .env")
    return OpenAI(api_key=key)


def _openai_embed(texts: list[str]) -> list[list[float]]:
    resp = _openai().embeddings.create(model=OPENAI_MODEL, input=texts, dimensions=EMBEDDING_DIM)
    return [d.embedding for d in sorted(resp.data, key=lambda d: d.index)]


def literal(vector: list[float]) -> str:
    return "[" + ",".join(f"{x:.6f}" for x in vector) + "]"


def embed_query(question: str) -> list[float]:
    if provider() == "openai":
        return _openai_embed([question])[0]
    # bge embeds queries with an instruction prefix; fastembed's query_embed adds it
    return [float(x) for x in next(iter(_local().query_embed(question)))]


def embed_texts(texts: list[str]) -> list[list[float]]:
    if provider() == "openai":
        return _openai_embed(texts)
    return [[float(x) for x in v] for v in _local().embed(texts)]


_SOURCES = {
    "regulation_chunks": "SELECT id, left(concat_ws(' ', article, title, text), :n) FROM regulation_chunks",
    "decisions": "SELECT id, left(concat_ws(' ', title, event, driver, team, decision_text,"
    " coalesce(reason_text, full_text)), :n) FROM decisions",
}


def embed_missing(everything: bool = False) -> dict[str, int]:
    """Embed every row whose embedding is NULL (new or re-ingested rows). Safe to re-run.

    `everything` clears all embeddings first (needed after switching provider). Rows are sorted
    by length so each batch pads to a similar size, and every batch is committed on its own, so
    an interrupted run keeps its progress.
    """
    name = provider()
    batch, max_chars = BATCH[name], MAX_CHARS[name]
    counts: dict[str, int] = {}
    for table, select in _SOURCES.items():
        with get_engine().begin() as conn:
            if everything:
                conn.execute(text(f"UPDATE {table} SET embedding = NULL"))
            rows = conn.execute(text(f"{select} WHERE embedding IS NULL"), {"n": max_chars}).all()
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
                log.info("%s (%s): %d/%d", table, name, min(i + batch, len(rows)), len(rows))
        counts[table] = len(rows)
    return counts
