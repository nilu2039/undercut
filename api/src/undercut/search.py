"""Search over decisions and regulation/guideline chunks: keyword, vector, or both fused.

Keyword search is Postgres full-text search. The question's words are OR-ed (`plainto_tsquery`
ANDs them, which returns nothing for chatty questions), so `ts_rank` rewards rows matching more.
Article IDs in the question ("B5.13.2", "App L Ch IV 2d") get an exact-match boost, since the
English parser splits them up.
Vector search ranks by cosine similarity of OpenAI embeddings (embeddings.py). Hybrid fuses the
two ranked lists with reciprocal rank fusion, so neither score scale has to be calibrated.
"""

from dataclasses import dataclass, field, replace

from sqlalchemy import TextClause, text

from undercut.db import get_engine
from undercut.decisions.header import citations

ID_BOOST = 1.0  # ts_rank values sit well below 1, so an exact article match always ranks first

# Same tsquery for both tables; `|` instead of `&` turns "all words" into "any word".
_IDS = "CAST(:ids AS text[])"
_QUERY = "replace(plainto_tsquery('english', :q)::text, '&', '|')::tsquery"

# Raw SQL on purpose (the rest of the code uses SQLAlchemy over models.py): full-text ranking with the
# OR-ed tsquery, pgvector distance and a UNION over two tables read far more clearly as SQL than as
# ORM expressions. Column names here must follow models.py by hand; the search eval catches breakage.

# Result columns: kind, ref, title, articles (decisions: cited; chunks: filled from ref in Python).
_DECISION = "'decision' AS kind, ref, title, coalesce(articles_cited, '{}') AS articles"
_CHUNK = "doc_type, ref, title, '{}'::text[]"

# shortcut: both queries rank every issue in regulation_chunks; filter to the latest issue once
# several are loaded.
_KEYWORD_SQL = text(f"""
    SELECT * FROM (
        SELECT {_DECISION},
               ts_rank(tsv, {_QUERY}) + CASE WHEN articles_cited && {_IDS} THEN {ID_BOOST} ELSE 0 END AS score
        FROM decisions
        WHERE tsv @@ {_QUERY} OR articles_cited && {_IDS}
        UNION ALL
        SELECT {_CHUNK}, ts_rank(tsv, {_QUERY}) + CASE WHEN article = ANY({_IDS}) THEN {ID_BOOST} ELSE 0 END
        FROM regulation_chunks
        WHERE tsv @@ {_QUERY} OR article = ANY({_IDS})
    ) hits
    ORDER BY score DESC
    LIMIT :k
""")

# Cosine similarity; each branch orders by distance on its own so the HNSW index is used.
_QV = "CAST(:qv AS vector)"
_VECTOR_SQL = text(f"""
    SELECT * FROM (
        (SELECT {_DECISION}, 1 - (embedding <=> {_QV}) AS score FROM decisions
         WHERE embedding IS NOT NULL ORDER BY embedding <=> {_QV} LIMIT :k)
        UNION ALL
        (SELECT {_CHUNK}, 1 - (embedding <=> {_QV}) FROM regulation_chunks
         WHERE embedding IS NOT NULL ORDER BY embedding <=> {_QV} LIMIT :k)
    ) hits
    ORDER BY score DESC
    LIMIT :k
""")

MODES = ("keyword", "vector", "hybrid")
RRF_K = 60  # the usual reciprocal-rank-fusion constant: score = sum of 1 / (60 + rank)
POOL = 50  # hybrid fuses the top 50 of each list


@dataclass
class Hit:
    kind: str  # 'decision' | 'regulation' | 'guideline'
    ref: str  # decision "2026/Las Vegas Grand Prix/64"; article "B5.13.2", "PG.85", "DSG.A"
    title: str | None
    score: float
    articles: list[str] = field(default_factory=list[str])  # cited (decision) or own ID (chunk)


def _run(sql: TextClause, params: dict[str, object]) -> list[Hit]:
    with get_engine().connect() as conn:
        rows = conn.execute(sql, params).all()
    # a chunk's only article is its own ref ("DSG.A" rather than the stored "A")
    return [
        Hit(row[0], row[1], row[2], float(row[4]), list(row[3]) if row[0] == "decision" else [row[1]])
        for row in rows
    ]


def keyword_search(question: str, k: int = 10) -> list[Hit]:
    return _run(_KEYWORD_SQL, {"q": question, "ids": citations(question), "k": k})


def vector_search(question: str, k: int = 10) -> list[Hit]:
    from undercut.embeddings import embed_query, literal

    return _run(_VECTOR_SQL, {"qv": literal(embed_query(question)), "k": k})


def hybrid_search(question: str, k: int = 10) -> list[Hit]:
    """Reciprocal rank fusion of keyword and vector results; Hit.score becomes the fused score."""
    fused: dict[str, Hit] = {}
    for hits in (keyword_search(question, POOL), vector_search(question, POOL)):
        for rank, hit in enumerate(hits, 1):
            best = fused.setdefault(hit.ref, replace(hit, score=0.0))
            best.score += 1 / (RRF_K + rank)
    return sorted(fused.values(), key=lambda h: h.score, reverse=True)[:k]


def search(question: str, k: int = 10, mode: str = "hybrid") -> list[Hit]:
    if mode not in MODES:
        raise ValueError(f"mode must be one of {MODES}, not {mode!r}")
    return {"keyword": keyword_search, "vector": vector_search, "hybrid": hybrid_search}[mode](question, k)
