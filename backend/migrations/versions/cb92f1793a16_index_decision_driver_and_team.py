"""index decision driver and team

Revision ID: cb92f1793a16
Revises: 422d11ac462e
Create Date: 2026-11-30 19:53:38.008780

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql
import pgvector.sqlalchemy


# revision identifiers, used by Alembic.
revision: str = 'cb92f1793a16'
down_revision: Union[str, Sequence[str], None] = '422d11ac462e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Postgres can't alter a generated column's expression: drop and re-add it (and its index).
def _set_tsv(expr: str) -> None:
    op.drop_index("ix_decisions_tsv", table_name="decisions", postgresql_using="gin")
    op.drop_column("decisions", "tsv")
    op.add_column(
        "decisions",
        sa.Column("tsv", postgresql.TSVECTOR(), sa.Computed(expr, persisted=True), nullable=True),
    )
    op.create_index("ix_decisions_tsv", "decisions", ["tsv"], unique=False, postgresql_using="gin")


def upgrade() -> None:
    """Upgrade schema."""
    _set_tsv("setweight(to_tsvector('english', coalesce(title, '') || ' ' || event || ' ' || coalesce(driver, '') || ' ' || coalesce(team, '')), 'A') || setweight(to_tsvector('english', coalesce(decision_text, '')), 'A') || setweight(to_tsvector('english', coalesce(reason_text, full_text)), 'B')")


def downgrade() -> None:
    """Downgrade schema."""
    _set_tsv("setweight(to_tsvector('english', coalesce(title, '')), 'A') || setweight(to_tsvector('english', coalesce(decision_text, '')), 'A') || setweight(to_tsvector('english', coalesce(reason_text, full_text)), 'B')")
