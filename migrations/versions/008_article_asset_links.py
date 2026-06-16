"""article asset links

Revision ID: 008
Revises: 007
Create Date: 2026-06-16 00:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "008"
down_revision: str | Sequence[str] | None = "007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "article_asset_links",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("article_id", sa.UUID(), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("market", sa.String(length=32), nullable=False),
        sa.Column("asset_class", sa.String(length=64), nullable=True),
        sa.Column("relationship", sa.String(length=64), nullable=True),
        sa.Column("direction_hint", sa.String(length=32), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=True),
        sa.Column("source", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["article_id"], ["articles.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "article_id",
            "symbol",
            "market",
            name="uq_article_asset_symbol_market",
        ),
    )
    op.create_index(
        "ix_article_asset_links_symbol_market",
        "article_asset_links",
        ["symbol", "market"],
    )
    op.create_index(
        "ix_article_asset_links_article_id",
        "article_asset_links",
        ["article_id"],
    )


def downgrade() -> None:
    op.drop_index("ix_article_asset_links_article_id", table_name="article_asset_links")
    op.drop_index("ix_article_asset_links_symbol_market", table_name="article_asset_links")
    op.drop_table("article_asset_links")
