"""pgvector extension + embeddings table with HNSW index

Revision ID: 0003
Revises: 0002
Create Date: 2026-08-05

"""

import sqlalchemy as sa
from pgvector.sqlalchemy import Vector

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None

EMBED_DIM = 1024  # keep in sync with app/models/embedding.py


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")

    op.create_table(
        "embeddings",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("content_hash", sa.String(64), nullable=False, unique=True),
        sa.Column("embedding", Vector(EMBED_DIM), nullable=False),
        sa.Column("model", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    # HNSW over IVFFlat: no training step, so it works on an empty/growing
    # table and keeps good recall as rows accumulate. Cosine matches the
    # normalized-similarity search queries.
    op.execute(
        "CREATE INDEX ix_embeddings_embedding_hnsw ON embeddings "
        "USING hnsw (embedding vector_cosine_ops)"
    )


def downgrade() -> None:
    op.drop_index("ix_embeddings_embedding_hnsw", table_name="embeddings")
    op.drop_table("embeddings")
