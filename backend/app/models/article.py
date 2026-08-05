from datetime import datetime

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base, utcnow


class ArticleStatus:
    """Pipeline stages."""

    PENDING = "pending"  # ingested, awaiting content extraction
    FETCHED = "fetched"  # content extracted, awaiting enrichment
    ENRICHED = "enriched"  # LLM enrichment complete
    FAILED = "failed"


class ContentSource:
    FEED = "feed"  # only the RSS summary was available (e.g. paywalled source)
    SCRAPED = "scraped"  # full text extracted from the article page


class Article(Base):
    __tablename__ = "articles"
    __table_args__ = (
        Index("ix_articles_content_hash", "content_hash"),
        Index("ix_articles_published_at", "published_at"),
        Index("ix_articles_feed_id", "feed_id"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    feed_id: Mapped[int] = mapped_column(ForeignKey("feeds.id"), nullable=False)

    url: Mapped[str] = mapped_column(Text, nullable=False)
    # Dedup gate: unique on the normalized-URL hash, enforced by the DB so
    # concurrent workers can't race past an application-level check.
    url_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    # Set after content extraction; keys the LLM-result cache in week 2 so the
    # same story arriving via two feeds is enriched once.
    content_hash: Mapped[str | None] = mapped_column(String(64))

    title: Mapped[str] = mapped_column(Text, nullable=False)
    summary: Mapped[str | None] = mapped_column(Text)
    content: Mapped[str | None] = mapped_column(Text)
    content_source: Mapped[str | None] = mapped_column(String(16))
    lang: Mapped[str | None] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(16), nullable=False, default=ArticleStatus.PENDING)

    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=utcnow
    )
