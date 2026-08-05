"""Ingest use-cases as plain functions over a Session.

Celery tasks stay thin wrappers around these, so the logic is testable
without a broker and reusable from scripts or the API.
"""

import logging
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ingest.dedup import url_hash
from app.ingest.fetcher import FeedEntry
from app.models import Article, Feed
from app.models.base import utcnow

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class IngestStats:
    seen: int
    inserted: int

    @property
    def skipped(self) -> int:
        return self.seen - self.inserted


def ingest_entries(session: Session, feed: Feed, entries: list[FeedEntry]) -> list[Article]:
    """Insert-or-skip each entry through the dedup gate.

    Returns only the newly inserted articles (the ones needing processing).
    The unique constraint on url_hash is the real guard; the pre-check just
    avoids burning sequence ids on the common already-seen case.
    """
    new_articles: list[Article] = []
    for entry in entries:
        digest = url_hash(entry.url)
        exists = session.execute(
            select(Article.id).where(Article.url_hash == digest)
        ).scalar_one_or_none()
        if exists is not None:
            continue

        article = Article(
            feed_id=feed.id,
            url=entry.url,
            url_hash=digest,
            title=entry.title,
            summary=entry.summary,
            lang=feed.lang,
            published_at=entry.published_at,
        )
        session.add(article)
        try:
            session.flush()
        except IntegrityError:
            # Lost a race with a concurrent worker — that's the constraint
            # doing its job, not an error.
            session.rollback()
            continue
        new_articles.append(article)

    return new_articles


def record_poll_success(
    session: Session, feed: Feed, *, etag: str | None, last_modified: str | None
) -> None:
    feed.etag = etag
    feed.last_modified = last_modified
    feed.last_success_at = utcnow()
    feed.last_error = None
    feed.consecutive_failures = 0
    session.add(feed)


def record_poll_failure(session: Session, feed: Feed, error: str) -> None:
    feed.last_error = error[:2000]
    feed.consecutive_failures += 1
    session.add(feed)
    logger.warning(
        "feed poll failed: feed_id=%s failures=%s error=%s",
        feed.id,
        feed.consecutive_failures,
        error,
    )
