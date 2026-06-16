"""signal news aggregation

Revision ID: 005
Revises: 004
Create Date: 2026-06-16 00:00:00.000000

"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "005"
down_revision: str | Sequence[str] | None = "004"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "article_analyses",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("article_id", sa.UUID(), nullable=False),
        sa.Column("language", sa.String(length=16), nullable=False),
        sa.Column("title_zh", sa.Text(), nullable=True),
        sa.Column("summary_zh", sa.Text(), nullable=True),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("entities", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("tickers", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("asset_classes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("source_reliability_score", sa.Integer(), nullable=False),
        sa.Column("market_sensitivity_score", sa.Integer(), nullable=False),
        sa.Column("novelty_score", sa.Integer(), nullable=False),
        sa.Column("persistence_score", sa.Integer(), nullable=False),
        sa.Column("cross_source_confirmation_score", sa.Integer(), nullable=False),
        sa.Column("asset_relevance_score", sa.Integer(), nullable=False),
        sa.Column("timeliness_score", sa.Integer(), nullable=False),
        sa.Column("final_signal_score", sa.Integer(), nullable=False),
        sa.Column("confidence", sa.String(length=32), nullable=False),
        sa.Column("reasoning_zh", sa.Text(), nullable=True),
        sa.Column("score_breakdown", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("regime_candidate", sa.Boolean(), nullable=False),
        sa.Column("ai_model", sa.String(length=128), nullable=True),
        sa.Column("prompt_version", sa.String(length=64), nullable=True),
        sa.Column(
            "analyzed_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["article_id"], ["articles.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("article_id"),
    )
    op.create_index(
        "ix_article_analyses_final_signal_score", "article_analyses", ["final_signal_score"]
    )
    op.create_index(
        "ix_article_analyses_regime_candidate", "article_analyses", ["regime_candidate"]
    )

    op.create_table(
        "news_clusters",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("cluster_key", sa.String(length=128), nullable=False),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("summary_zh", sa.Text(), nullable=True),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("asset_classes", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("tickers", postgresql.JSONB(astext_type=sa.Text()), nullable=False),
        sa.Column("representative_article_id", sa.UUID(), nullable=True),
        sa.Column("final_signal_score", sa.Integer(), nullable=False),
        sa.Column("article_count", sa.Integer(), nullable=False),
        sa.Column("source_count", sa.Integer(), nullable=False),
        sa.Column("first_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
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
        sa.ForeignKeyConstraint(["representative_article_id"], ["articles.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("cluster_key"),
    )
    op.create_index("ix_news_clusters_final_signal_score", "news_clusters", ["final_signal_score"])
    op.create_index("ix_news_clusters_last_seen_at", "news_clusters", ["last_seen_at"])
    op.create_index("ix_news_clusters_status", "news_clusters", ["status"])

    op.create_table(
        "news_cluster_articles",
        sa.Column("cluster_id", sa.UUID(), nullable=False),
        sa.Column("article_id", sa.UUID(), nullable=False),
        sa.Column("similarity_score", sa.Integer(), nullable=False),
        sa.Column("is_representative", sa.Boolean(), nullable=False),
        sa.Column(
            "added_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["article_id"], ["articles.id"]),
        sa.ForeignKeyConstraint(["cluster_id"], ["news_clusters.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("cluster_id", "article_id"),
    )


def downgrade() -> None:
    op.drop_table("news_cluster_articles")
    op.drop_index("ix_news_clusters_status", table_name="news_clusters")
    op.drop_index("ix_news_clusters_last_seen_at", table_name="news_clusters")
    op.drop_index("ix_news_clusters_final_signal_score", table_name="news_clusters")
    op.drop_table("news_clusters")
    op.drop_index("ix_article_analyses_regime_candidate", table_name="article_analyses")
    op.drop_index("ix_article_analyses_final_signal_score", table_name="article_analyses")
    op.drop_table("article_analyses")
