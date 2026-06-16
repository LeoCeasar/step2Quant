"""dynamic card types

Revision ID: 003
Revises: 002
Create Date: 2026-06-06 00:00:00.000000

"""
import uuid
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "003"
down_revision: str | Sequence[str] | None = "002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    card_types = op.create_table(
        "knowledge_card_types",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("slug", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("slug"),
    )
    op.bulk_insert(
        card_types,
        [
            {
                "id": uuid.uuid4(),
                "slug": "basic",
                "name": "Basic",
                "description": None,
                "sort_order": 0,
            },
            {
                "id": uuid.uuid4(),
                "slug": "strategy",
                "name": "Strategy",
                "description": None,
                "sort_order": 1,
            },
        ],
    )
    op.alter_column(
        "knowledge_cards",
        "card_type",
        type_=sa.String(length=64),
        existing_nullable=False,
        postgresql_using="card_type::text",
        server_default="basic",
    )
    op.execute("DROP TYPE card_type")


def downgrade() -> None:
    card_type = sa.Enum("basic", "strategy", name="card_type")
    card_type.create(op.get_bind(), checkfirst=True)
    op.alter_column(
        "knowledge_cards",
        "card_type",
        existing_type=sa.String(length=64),
        existing_nullable=False,
        server_default=None,
    )
    op.alter_column(
        "knowledge_cards",
        "card_type",
        type_=card_type,
        existing_nullable=False,
        postgresql_using="card_type::card_type",
        server_default=None,
    )
    op.drop_table("knowledge_card_types")
