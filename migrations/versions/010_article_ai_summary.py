"""article ai summary

Revision ID: 010
Revises: 009
Create Date: 2026-06-19 00:00:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "010"
down_revision: str | Sequence[str] | None = "009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("articles", sa.Column("ai_summary", sa.Text(), nullable=True))
    op.add_column("articles", sa.Column("ai_summary_at", sa.DateTime(timezone=True), nullable=True))


def downgrade() -> None:
    op.drop_column("articles", "ai_summary_at")
    op.drop_column("articles", "ai_summary")
