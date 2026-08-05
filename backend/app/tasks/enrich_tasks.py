import logging

import anthropic
from sqlalchemy import select

from app.config import get_settings
from app.db import session_scope
from app.enrich.llm import EnrichmentError, LLMEnricher
from app.enrich.service import DailyBudgetExceeded
from app.enrich.service import enrich_article as enrich_article_svc
from app.models import Article, ArticleStatus
from app.tasks.base import DeadLetterTask
from app.tasks.celery_app import celery

logger = logging.getLogger(__name__)
settings = get_settings()

_missing_key_warned = False


def _enrichment_enabled() -> bool:
    """Without an API key the pipeline still ingests; articles simply stay
    at 'fetched' until a key is configured — then the beat sweep drains them."""
    global _missing_key_warned
    if settings.anthropic_api_key:
        return True
    if not _missing_key_warned:
        logger.warning("EASYNEWS_ANTHROPIC_API_KEY not set — enrichment disabled")
        _missing_key_warned = True
    return False


@celery.task
def enrich_pending() -> int:
    """Beat sweep: enqueue fetched-but-unenriched articles.

    Also the natural retry path for articles parked by the budget breaker —
    once the UTC day rolls over, the sweep picks them up again.
    """
    if not _enrichment_enabled():
        return 0
    with session_scope() as session:
        ids = (
            session.execute(
                select(Article.id)
                .where(Article.status == ArticleStatus.FETCHED)
                .order_by(Article.id)
                .limit(settings.enrich_batch_size)
            )
            .scalars()
            .all()
        )
    for article_id in ids:
        enrich_article.delay(article_id)
    return len(ids)


@celery.task(
    base=DeadLetterTask,
    bind=True,
    autoretry_for=(
        anthropic.APIConnectionError,
        anthropic.RateLimitError,
        anthropic.InternalServerError,
        EnrichmentError,
    ),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=3,
)
def enrich_article(self, article_id: int) -> dict:
    if not _enrichment_enabled():
        return {"article_id": article_id, "skipped": "no_api_key"}
    try:
        with session_scope() as session:
            status = enrich_article_svc(session, article_id, LLMEnricher())
    except DailyBudgetExceeded as exc:
        # Not a failure — park the article (stays 'fetched') and let the
        # beat sweep re-enqueue it after the day rolls over.
        logger.warning("budget breaker tripped: %s", exc)
        return {"article_id": article_id, "deferred": "daily_budget"}

    return {"article_id": article_id, "status": status}
