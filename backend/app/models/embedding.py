from datetime import datetime

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, utcnow

# Fixed at migration time (vector columns are dimension-typed in Postgres);
# EASYNEWS_EMBED_DIM must agree with this.
EMBED_DIM = 1024


class Embedding(Base):
    """Semantic vector per unique content, keyed by content hash like the
    enrichment cache. Postgres-only (pgvector) — excluded from SQLite unit
    tests; covered by live smoke tests instead."""

    __tablename__ = "embeddings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    content_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    embedding: Mapped[list[float]] = mapped_column(Vector(EMBED_DIM), nullable=False)
    model: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
