"""enrichments table

Revision ID: 0002
Revises: 0001
Create Date: 2026-08-05

"""

import sqlalchemy as sa

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "enrichments",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("content_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("sentiment", sa.String(16), nullable=False),
        sa.Column("entities", sa.JSON(), nullable=False),
        sa.Column("model", sa.String(64), nullable=False),
        sa.Column("input_tokens", sa.Integer(), nullable=False),
        sa.Column("output_tokens", sa.Integer(), nullable=False),
        sa.Column("cost_usd", sa.Float(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_enrichments_created_at", "enrichments", ["created_at"])
    op.create_index("ix_enrichments_category", "enrichments", ["category"])


def downgrade() -> None:
    op.drop_index("ix_enrichments_category", table_name="enrichments")
    op.drop_index("ix_enrichments_created_at", table_name="enrichments")
    op.drop_table("enrichments")
