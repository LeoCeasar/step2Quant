"""source metadata

Revision ID: 006
Revises: 005
Create Date: 2026-06-16 00:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "006"
down_revision: str | Sequence[str] | None = "005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "sources",
        sa.Column("source_type", sa.String(length=64), server_default="other", nullable=False),
    )
    op.add_column("sources", sa.Column("region", sa.String(length=64), nullable=True))
    op.add_column(
        "sources",
        sa.Column(
            "asset_scope",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'[]'::jsonb"),
            nullable=False,
        ),
    )
    op.add_column(
        "sources",
        sa.Column("reliability_weight", sa.Integer(), server_default="5", nullable=False),
    )
    op.add_column(
        "sources",
        sa.Column("legal_mode", sa.String(length=32), server_default="metadata", nullable=False),
    )
    op.add_column(
        "sources", sa.Column("priority", sa.Integer(), server_default="50", nullable=False)
    )
    op.add_column(
        "sources",
        sa.Column("poll_interval_minutes", sa.Integer(), server_default="1440", nullable=False),
    )


def downgrade() -> None:
    op.drop_column("sources", "poll_interval_minutes")
    op.drop_column("sources", "priority")
    op.drop_column("sources", "legal_mode")
    op.drop_column("sources", "reliability_weight")
    op.drop_column("sources", "asset_scope")
    op.drop_column("sources", "region")
    op.drop_column("sources", "source_type")
