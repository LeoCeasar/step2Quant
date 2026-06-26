"""widen research_agent_outputs conclusion/confidence to Text

Real LLMs return prose in the agent "conclusion" (and occasionally non-enum
"confidence"), which overflowed the previous VARCHAR(32) and crashed report
generation with StringDataRightTruncation.

Revision ID: 013
Revises: 012
Create Date: 2026-06-26 00:00:00.000000
"""
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "013"
down_revision: str | Sequence[str] | None = "012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.alter_column(
        "research_agent_outputs",
        "conclusion",
        existing_type=sa.String(length=32),
        type_=sa.Text(),
        existing_nullable=True,
    )
    op.alter_column(
        "research_agent_outputs",
        "confidence",
        existing_type=sa.String(length=32),
        type_=sa.Text(),
        existing_nullable=False,
        existing_server_default=None,
    )


def downgrade() -> None:
    op.alter_column(
        "research_agent_outputs",
        "confidence",
        existing_type=sa.Text(),
        type_=sa.String(length=32),
        existing_nullable=False,
    )
    op.alter_column(
        "research_agent_outputs",
        "conclusion",
        existing_type=sa.Text(),
        type_=sa.String(length=32),
        existing_nullable=True,
    )
