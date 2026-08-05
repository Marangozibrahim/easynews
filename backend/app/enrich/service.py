"""Enrichment use-cases as plain functions over a Session.

Same pattern as app/ingest/service.py: Celery tasks stay thin, logic here is
testable with an in-memory DB and a stub enricher.
"""

import logging
from datetime import UTC, datetime, time
from typing import Protocol

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.enrich.llm import EnrichmentOutcome
from app.models import Article, ArticleStatus, Enrichment
from app.models.base import utcnow

logger = logging.getLogger(__name__)


class Enricher(Protocol):
    def enrich(self, *, title: str, content: str | None) -> EnrichmentOutcome: ...


class DailyBudgetExceeded(Exception):
    """Circuit breaker: today's LLM spend hit the configured cap."""


def spend_today_usd(session: Session) -> float:
    day_start = datetime.combine(utcnow().date(), time.min, tzinfo=UTC)
    total = session.execute(
        select(func.coalesce(func.sum(Enrichment.cost_usd), 0.0)).where(
            Enrichment.created_at >= day_start
        )
    ).scalar_one()
    return float(total)


def enrich_article(session: Session, article_id: int, enricher: Enricher) -> str:
    """Enrich one fetched article. Returns a short status string for logging.

    Cache-first: an existing enrichment row for this content_hash means the
    same story already cost us an LLM call via another feed — reuse it.
    """
    article = session.get(Article, article_id)
    if article is None:
        return "missing"
    if article.status != ArticleStatus.FETCHED or article.content_hash is None:
        return "not_ready"

    cached = session.execute(
        select(Enrichment.id).where(Enrichment.content_hash == article.content_hash)
    ).scalar_one_or_none()
    if cached is not None:
        article.status = ArticleStatus.ENRICHED
        session.add(article)
        return "cache_hit"

    settings = get_settings()
    if spend_today_usd(session) >= settings.daily_budget_usd:
        raise DailyBudgetExceeded(f"daily LLM budget of ${settings.daily_budget_usd} reached")

    outcome = enricher.enrich(title=article.title, content=article.content)

    session.add(
        Enrichment(
            content_hash=article.content_hash,
            category=outcome.result.category,
            summary=outcome.result.summary,
            sentiment=outcome.result.sentiment,
            entities=[e.model_dump() for e in outcome.result.entities],
            model=outcome.model,
            input_tokens=outcome.input_tokens,
            output_tokens=outcome.output_tokens,
            cost_usd=outcome.cost_usd,
        )
    )
    try:
        session.flush()
    except IntegrityError:
        # Concurrent worker enriched the same content first — its row wins,
        # ours was a duplicate spend we log and move past.
        session.rollback()
        logger.info("lost enrichment race for content_hash=%s", article.content_hash)
        article = session.get(Article, article_id)

    article.status = ArticleStatus.ENRICHED
    session.add(article)
    return "enriched"
