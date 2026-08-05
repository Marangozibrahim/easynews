"""Embedding pipeline + semantic search over pgvector."""

import logging
from typing import Protocol

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models import Article, Embedding, Enrichment, Feed

logger = logging.getLogger(__name__)


class Embedder(Protocol):
    def embed_documents(self, texts: list[str]) -> list[list[float]]: ...
    def embed_query(self, text: str) -> list[float]: ...


def embed_text_for(title: str, summary: str) -> str:
    """What we embed: title + enriched summary. Compact, multilingual, and
    already the semantic gist — full bodies would cost more and embed worse."""
    return f"{title}\n{summary}"


def pending_embeddings(session: Session, limit: int) -> list[tuple[str, str, str]]:
    """(content_hash, title, summary) for enriched content with no vector yet."""
    rows = session.execute(
        select(Enrichment.content_hash, func.min(Article.title), func.min(Enrichment.summary))
        .join(Article, Article.content_hash == Enrichment.content_hash)
        .outerjoin(Embedding, Embedding.content_hash == Enrichment.content_hash)
        .where(Embedding.id.is_(None))
        .group_by(Enrichment.content_hash)
        .limit(limit)
    ).all()
    return [(h, t, s) for h, t, s in rows]


def embed_batch(session: Session, embedder: Embedder, batch: list[tuple[str, str, str]]) -> int:
    """One provider call for the whole batch, then insert-or-skip per row."""
    if not batch:
        return 0
    settings = get_settings()
    vectors = embedder.embed_documents([embed_text_for(t, s) for _, t, s in batch])

    inserted = 0
    for (content_hash, _, _), vector in zip(batch, vectors, strict=True):
        session.add(
            Embedding(
                content_hash=content_hash,
                embedding=vector,
                model=settings.embed_model,
            )
        )
        try:
            session.flush()
            inserted += 1
        except IntegrityError:
            session.rollback()  # concurrent sweep won the race; fine
    return inserted


def search_articles(
    session: Session, embedder: Embedder, query: str, limit: int = 20
) -> list[dict]:
    query_vector = embedder.embed_query(query)
    distance = Embedding.embedding.cosine_distance(query_vector).label("distance")

    rows = session.execute(
        select(Article, Enrichment, Feed.name, distance)
        .join(Enrichment, Article.content_hash == Enrichment.content_hash)
        .join(Embedding, Embedding.content_hash == Article.content_hash)
        .join(Feed, Article.feed_id == Feed.id)
        .order_by(distance)
        .limit(limit)
    ).all()

    return [
        {
            "id": article.id,
            "title": article.title,
            "url": article.url,
            "feed": feed_name,
            "lang": article.lang,
            "category": enrichment.category,
            "summary": enrichment.summary,
            "sentiment": enrichment.sentiment,
            "published_at": article.published_at,
            "similarity": round(1.0 - float(dist), 4),
        }
        for article, enrichment, feed_name, dist in rows
    ]
