"""Keyword search over decisions and regulation/guideline chunks (Postgres full-text search).

The question's words are OR-ed (`plainto_tsquery` ANDs them, which returns nothing for chatty
questions), so `ts_rank` rewards rows matching more of them. Article IDs found in the question
("B5.13.2", "App L Ch IV 2d") get an exact-match boost, since the English parser splits them up.
"""

from dataclasses import dataclass, field

from sqlalchemy import text

from undercut.db import get_engine
from undercut.decisions.header import citations

ID_BOOST = 1.0  # ts_rank values sit well below 1, so an exact article match always ranks first

# Same tsquery for both tables; `|` instead of `&` turns "all words" into "any word".
_IDS = "CAST(:ids AS text[])"
_QUERY = "replace(plainto_tsquery('english', :q)::text, '&', '|')::tsquery"

# shortcut: ranks every issue in regulation_chunks; filter to the latest issue once several are loaded.
_SQL = text(f"""
    SELECT * FROM (
        SELECT 'decision' AS kind, season::text || '/' || event || '/' || doc_number AS ref, title,
               coalesce(articles_cited, '{{}}') AS articles,
               ts_rank(tsv, {_QUERY}) + CASE WHEN articles_cited && {_IDS} THEN {ID_BOOST} ELSE 0 END AS score
        FROM decisions
        WHERE tsv @@ {_QUERY} OR articles_cited && {_IDS}
        UNION ALL
        SELECT doc_type, CASE WHEN doc_type = 'guideline' AND article NOT LIKE section || '.%'
                              THEN section || '.' || article ELSE article END,
               title, '{{}}'::text[],
               ts_rank(tsv, {_QUERY}) + CASE WHEN article = ANY({_IDS}) THEN {ID_BOOST} ELSE 0 END
        FROM regulation_chunks
        WHERE tsv @@ {_QUERY} OR article = ANY({_IDS})
    ) hits
    ORDER BY score DESC
    LIMIT :k
""")


@dataclass
class Hit:
    kind: str  # 'decision' | 'regulation' | 'guideline'
    ref: str  # decision "2026/Las Vegas Grand Prix/64"; article "B5.13.2", "PG.85", "DSG.A"
    title: str | None
    score: float
    articles: list[str] = field(default_factory=list[str])  # cited (decision) or own ID (chunk)


def search(question: str, k: int = 10) -> list[Hit]:
    ids = citations(question)
    with get_engine().connect() as conn:
        rows = conn.execute(_SQL, {"q": question, "ids": ids, "k": k}).all()
    # a chunk's only article is its own ref ("DSG.A" rather than the stored "A")
    return [
        Hit(
            row.kind,
            row.ref,
            row.title,
            float(row.score),
            list(row.articles) if row.kind == "decision" else [row.ref],
        )
        for row in rows
    ]
