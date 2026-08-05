import logging

from celery import Task
from sqlalchemy import select

from app.config import get_settings
from app.db import session_scope
from app.ingest.dedup import content_hash
from app.ingest.extractor import ExtractionError, extract_content
from app.ingest.fetcher import FeedFetchError, FeedParseError, fetch_feed
from app.ingest.service import (
    ingest_entries,
    record_poll_failure,
    record_poll_success,
)
from app.models import Article, ArticleStatus, DeadLetter, Feed
from app.tasks.celery_app import celery

logger = logging.getLogger(__name__)
settings = get_settings()


class DeadLetterTask(Task):
    """Base task: after retries are exhausted, record the failure in the DLQ."""

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        with session_scope() as session:
            session.add(
                DeadLetter(
                    task_name=self.name,
                    payload={"args": list(args), "kwargs": kwargs},
                    error=f"{type(exc).__name__}: {exc}",
                )
            )


@celery.task
def poll_all_feeds() -> int:
    """Beat entrypoint: fan out one poll task per enabled feed."""
    with session_scope() as session:
        feed_ids = session.execute(select(Feed.id).where(Feed.enabled)).scalars().all()
    for feed_id in feed_ids:
        poll_feed.delay(feed_id)
    return len(feed_ids)


@celery.task
def poll_feed(feed_id: int) -> dict:
    """Poll one feed. Failures are isolated: recorded on the feed's health
    fields, never raised — one broken source must not affect the others.
    No task-level retry either: the next beat cycle is the retry."""
    with session_scope() as session:
        feed = session.get(Feed, feed_id)
        if feed is None or not feed.enabled:
            return {"feed_id": feed_id, "skipped": True}

        try:
            result = fetch_feed(feed.url, etag=feed.etag, last_modified=feed.last_modified)
        except (FeedFetchError, FeedParseError) as exc:
            record_poll_failure(session, feed, str(exc))
            return {"feed_id": feed_id, "error": str(exc)}

        record_poll_success(session, feed, etag=result.etag, last_modified=result.last_modified)
        if result.not_modified:
            return {"feed_id": feed_id, "not_modified": True}

        new_articles = ingest_entries(session, feed, result.entries)
        new_ids = [a.id for a in new_articles]

    for article_id in new_ids:
        process_article.delay(article_id)

    logger.info("polled feed_id=%s new=%s", feed_id, len(new_ids))
    return {"feed_id": feed_id, "new": len(new_ids)}


@celery.task(
    base=DeadLetterTask,
    bind=True,
    autoretry_for=(ExtractionError,),
    retry_backoff=True,
    retry_backoff_max=settings.article_retry_backoff_max,
    retry_jitter=True,
    max_retries=settings.article_max_retries,
)
def process_article(self, article_id: int) -> dict:
    """Fetch full text for a pending article. Transient fetch errors retry
    with exponential backoff; terminal failure lands in the DLQ."""
    with session_scope() as session:
        article = session.get(Article, article_id)
        if article is None:
            return {"article_id": article_id, "skipped": True}
        if article.status != ArticleStatus.PENDING:
            return {"article_id": article_id, "already_processed": True}

        try:
            extracted = extract_content(article.url, feed_summary=article.summary)
        except ExtractionError:
            if self.request.retries >= self.max_retries:
                article.status = ArticleStatus.FAILED
                session.add(article)
            raise

        article.content = extracted.content
        article.content_source = extracted.source
        article.content_hash = content_hash(article.title, extracted.content)
        article.status = ArticleStatus.FETCHED
        session.add(article)

    return {"article_id": article_id, "status": ArticleStatus.FETCHED}
