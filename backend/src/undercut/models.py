"""Database schema. Hand-written; migrations in migrations/versions mirror it.

Keyword search uses a generated `tsv` column per table (Postgres full-text search).
`embedding` is a pgvector column sized for the OpenAI model in embeddings.py, with an
HNSW index for cosine distance.
"""

import datetime as dt
from typing import Any

from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    ARRAY,
    Computed,
    Date,
    DateTime,
    Index,
    Integer,
    String,
    Text,
    Time,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import TSVECTOR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

EMBEDDING_DIM = 384  # OpenAI text-embedding-3-small, shortened (embeddings.py); change = migration


class Base(DeclarativeBase):
    pass


class RegulationChunk(Base):
    """One row per article, lettered item, appendix part, or guideline entry of one issue.

    `article` is the ID as cited: "B1.6.3", item "B1.6.3a", "APPENDIX B1.2", or for
    guidelines "L" (Driving Standards section L) / "PG.42" (Penalty Guidelines row 42).
    """

    __tablename__ = "regulation_chunks"
    __table_args__ = (
        UniqueConstraint("doc_type", "section", "article", "issue", name="uq_reg_chunk"),
        Index("ix_reg_chunks_tsv", "tsv", postgresql_using="gin"),
        Index("ix_reg_chunks_article", "section", "article"),
        Index("ix_reg_chunks_ref", "ref"),
        Index(
            "ix_reg_chunks_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    doc_type: Mapped[str] = mapped_column(String(16))  # 'regulation' | 'guideline'
    section: Mapped[str] = mapped_column(String(16))  # 'A'..'F', or e.g. 'DSG' / 'PG'
    article: Mapped[str] = mapped_column(String(32))  # e.g. 'B1.6.3a'
    # The ref used in search, answers and citations: "B1.6.3a", "PG.42", and "DSG.L" for guideline
    # sections stored as plain letters. Not unique: one row per issue.
    ref: Mapped[str] = mapped_column(
        String(48),
        Computed(
            "CASE WHEN doc_type = 'guideline' AND article NOT LIKE section || '.%'"
            " THEN section || '.' || article ELSE article END",
            persisted=True,
        ),
    )
    parent_article: Mapped[str | None] = mapped_column(String(32))
    kind: Mapped[str] = mapped_column(String(16))  # article | item | appendix | guideline
    part: Mapped[str | None] = mapped_column(Text)  # "ARTICLE B1: ORGANISATION OF A COMPETITION"
    title: Mapped[str | None] = mapped_column(Text)  # breadcrumb: "Safety Car (SC) › During a SC Deployment"
    text: Mapped[str] = mapped_column(Text)
    pages: Mapped[list[int] | None] = mapped_column(ARRAY(Integer))
    issue: Mapped[int] = mapped_column(Integer)
    issue_date: Mapped[dt.date | None] = mapped_column(Date)
    source_pdf: Mapped[str] = mapped_column(Text)
    embedding: Mapped[Any] = mapped_column(Vector(EMBEDDING_DIM), nullable=True)  # numpy array when loaded
    tsv = mapped_column(
        TSVECTOR,
        Computed(
            "setweight(to_tsvector('english', coalesce(article, '') || ' ' || coalesce(title, '')), 'A')"
            " || setweight(to_tsvector('english', text), 'B')",
            persisted=True,
        ),
    )


class RegulationChange(Base):
    __tablename__ = "regulation_changes"
    __table_args__ = (Index("ix_reg_changes_article", "section", "article"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    section: Mapped[str] = mapped_column(String(16))
    article: Mapped[str] = mapped_column(String(32))
    from_issue: Mapped[int | None] = mapped_column(Integer)
    to_issue: Mapped[int] = mapped_column(Integer)
    change_type: Mapped[str] = mapped_column(String(16))  # added | removed | modified
    source: Mapped[str] = mapped_column(String(16))  # pink_marks | issue_diff
    old_text: Mapped[str | None] = mapped_column(Text)
    new_text: Mapped[str | None] = mapped_column(Text)
    added_text: Mapped[str | None] = mapped_column(Text)  # pink fragments (pink_marks only)
    removed_text: Mapped[str | None] = mapped_column(Text)  # struck-through fragments (pink_marks only)
    effective_date: Mapped[dt.date | None] = mapped_column(Date)


class Decision(Base):
    """One row per stewards' decision document."""

    __tablename__ = "decisions"
    __table_args__ = (
        UniqueConstraint("season", "event", "doc_number", name="uq_decision_doc"),
        Index("ix_decisions_tsv", "tsv", postgresql_using="gin"),
        Index("ix_decisions_articles", "articles_cited", postgresql_using="gin"),
        Index("ix_decisions_ref", "ref", unique=True),
        Index(
            "ix_decisions_embedding",
            "embedding",
            postgresql_using="hnsw",
            postgresql_ops={"embedding": "vector_cosine_ops"},
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    season: Mapped[int] = mapped_column(Integer)
    doc_number: Mapped[int] = mapped_column(Integer)
    # The ref used everywhere (search, answers, citations, API): "2026/Las Vegas Grand Prix/64".
    ref: Mapped[str] = mapped_column(
        Text, Computed("season::text || '/' || event || '/' || doc_number::text", persisted=True)
    )
    event: Mapped[str] = mapped_column(Text)
    session: Mapped[str | None] = mapped_column(Text)
    # Attribute names shadow the stdlib types inside this class body, hence `dt.` everywhere.
    date: Mapped[dt.date | None] = mapped_column(Date)
    time: Mapped[dt.time | None] = mapped_column(Time)
    addressed_to: Mapped[list[str] | None] = mapped_column(ARRAY(Text))  # header "To:"
    title: Mapped[str] = mapped_column(Text)
    # From the "No / Driver" and "Competitor" lines (single-driver decisions only):
    driver: Mapped[str | None] = mapped_column(Text)
    car_number: Mapped[int | None] = mapped_column(Integer)
    team: Mapped[str | None] = mapped_column(Text)
    # Filled by LLM extraction (decisions/extract.py, `undercut extract`):
    offence_type: Mapped[str | None] = mapped_column(Text)
    articles_cited: Mapped[list[str] | None] = mapped_column(ARRAY(Text))
    penalty_type: Mapped[str | None] = mapped_column(Text)
    penalty_value: Mapped[str | None] = mapped_column(Text)
    penalty_points: Mapped[int | None] = mapped_column(Integer)
    outcome: Mapped[str | None] = mapped_column(String(32))
    # From the PDF:
    decision_text: Mapped[str | None] = mapped_column(Text)  # header "Decision:" block
    reason_text: Mapped[str | None] = mapped_column(Text)
    full_text: Mapped[str] = mapped_column(Text)
    source_url: Mapped[str] = mapped_column(Text, unique=True)
    source_pdf: Mapped[str] = mapped_column(Text)
    fetched_at: Mapped[dt.datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    embedding: Mapped[Any] = mapped_column(Vector(EMBEDDING_DIM), nullable=True)  # numpy array when loaded
    tsv = mapped_column(
        TSVECTOR,
        Computed(
            "setweight(to_tsvector('english', coalesce(title, '') || ' ' || event"
            " || ' ' || coalesce(driver, '') || ' ' || coalesce(team, '')), 'A')"
            " || setweight(to_tsvector('english', coalesce(decision_text, '')), 'A')"
            " || setweight(to_tsvector('english', coalesce(reason_text, full_text)), 'B')",
            persisted=True,
        ),
    )
