"""event candidates

Revision ID: 007
Revises: 006
Create Date: 2026-06-16 00:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "007"
down_revision: str | Sequence[str] | None = "006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "event_candidates",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("cluster_id", sa.UUID(), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("region", sa.String(length=64), nullable=True),
        sa.Column("asset_classes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("impact_direction", sa.String(length=32), nullable=False),
        sa.Column("regime_score", sa.Integer(), nullable=False),
        sa.Column("confidence", sa.String(length=32), nullable=False),
        sa.Column("evidence_article_ids", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["cluster_id"], ["news_clusters.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_event_candidates_status", "event_candidates", ["status"])
    op.create_index("ix_event_candidates_cluster_id", "event_candidates", ["cluster_id"])


def downgrade() -> None:
    op.drop_index("ix_event_candidates_cluster_id", table_name="event_candidates")
    op.drop_index("ix_event_candidates_status", table_name="event_candidates")
    op.drop_table("event_candidates")
