"""research workbench

Revision ID: 011
Revises: 010
Create Date: 2026-06-25 00:00:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "011"
down_revision: str | Sequence[str] | None = "010"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "research_reports",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("report_type", sa.String(length=64), nullable=False),
        sa.Column("subject_name", sa.String(length=256), nullable=False),
        sa.Column("ticker", sa.String(length=32), nullable=True),
        sa.Column("market", sa.String(length=32), nullable=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("recommendation", sa.String(length=32), nullable=True),
        sa.Column("confidence", sa.String(length=32), nullable=True),
        sa.Column("brief", sa.JSON(), nullable=False),
        sa.Column("structured", sa.JSON(), nullable=False),
        sa.Column("body_md", sa.Text(), nullable=True),
        sa.Column("error", sa.Text(), nullable=True),
        sa.Column("generated_at", sa.DateTime(timezone=True), nullable=True),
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
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "research_agent_outputs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("report_id", sa.UUID(), nullable=False),
        sa.Column("agent_key", sa.String(length=64), nullable=False),
        sa.Column("role", sa.String(length=64), nullable=False),
        sa.Column("source_project", sa.String(length=64), nullable=False),
        sa.Column("conclusion", sa.String(length=32), nullable=True),
        sa.Column("score", sa.Integer(), nullable=True),
        sa.Column("confidence", sa.String(length=32), nullable=False),
        sa.Column("content_md", sa.Text(), nullable=False),
        sa.Column("structured", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["report_id"], ["research_reports.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("report_id", "agent_key", name="uq_research_agent_report_key"),
    )
    op.create_index(
        "ix_research_agent_outputs_report_id",
        "research_agent_outputs",
        ["report_id"],
    )

    op.create_table(
        "research_evidence",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("report_id", sa.UUID(), nullable=False),
        sa.Column("source_type", sa.String(length=64), nullable=False),
        sa.Column("article_id", sa.UUID(), nullable=True),
        sa.Column("cluster_id", sa.UUID(), nullable=True),
        sa.Column("card_id", sa.UUID(), nullable=True),
        sa.Column("event_id", sa.UUID(), nullable=True),
        sa.Column("title", sa.Text(), nullable=False),
        sa.Column("url", sa.Text(), nullable=True),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("claim", sa.Text(), nullable=False),
        sa.Column("metric_name", sa.String(length=128), nullable=True),
        sa.Column("metric_value", sa.String(length=128), nullable=True),
        sa.Column("metric_unit", sa.String(length=64), nullable=True),
        sa.Column("confidence", sa.String(length=32), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["article_id"], ["articles.id"]),
        sa.ForeignKeyConstraint(["card_id"], ["knowledge_cards.id"]),
        sa.ForeignKeyConstraint(["cluster_id"], ["news_clusters.id"]),
        sa.ForeignKeyConstraint(["event_id"], ["market_events.id"]),
        sa.ForeignKeyConstraint(["report_id"], ["research_reports.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_research_evidence_report_id", "research_evidence", ["report_id"])

    op.create_table(
        "research_audits",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("report_id", sa.UUID(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("checks", sa.JSON(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["report_id"], ["research_reports.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_research_audits_report_id", "research_audits", ["report_id"])

    op.create_table(
        "research_exports",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("report_id", sa.UUID(), nullable=False),
        sa.Column("format", sa.String(length=16), nullable=False),
        sa.Column("file_path", sa.String(length=512), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["report_id"], ["research_reports.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("report_id", "format", name="uq_research_export_report_format"),
    )
    op.create_index("ix_research_exports_report_id", "research_exports", ["report_id"])


def downgrade() -> None:
    op.drop_index("ix_research_exports_report_id", table_name="research_exports")
    op.drop_table("research_exports")
    op.drop_index("ix_research_audits_report_id", table_name="research_audits")
    op.drop_table("research_audits")
    op.drop_index("ix_research_evidence_report_id", table_name="research_evidence")
    op.drop_table("research_evidence")
    op.drop_index(
        "ix_research_agent_outputs_report_id",
        table_name="research_agent_outputs",
    )
    op.drop_table("research_agent_outputs")
    op.drop_table("research_reports")
