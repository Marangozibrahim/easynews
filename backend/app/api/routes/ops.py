"""Observability endpoints: pipeline metrics, feed health, DLQ inspection."""

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.enrich.service import spend_today_usd
from app.models import Article, ArticleStatus, DeadLetter, Enrichment, Feed

router = APIRouter(tags=["ops"])


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/feeds/health")
def feeds_health(db: Session = Depends(get_db)) -> list[dict]:
    feeds = db.execute(select(Feed).order_by(Feed.id)).scalars().all()
    return [
        {
            "id": f.id,
            "name": f.name,
            "url": f.url,
            "lang": f.lang,
            "enabled": f.enabled,
            "last_success_at": f.last_success_at,
            "consecutive_failures": f.consecutive_failures,
            "last_error": f.last_error,
        }
        for f in feeds
    ]


@router.get("/metrics")
def metrics(db: Session = Depends(get_db)) -> dict:
    by_status = dict(
        db.execute(select(Article.status, func.count()).group_by(Article.status)).all()
    )
    enriched_articles = by_status.get(ArticleStatus.ENRICHED, 0)
    llm_calls = db.execute(select(func.count()).select_from(Enrichment)).scalar_one()

    total_cost, total_in, total_out = db.execute(
        select(
            func.coalesce(func.sum(Enrichment.cost_usd), 0.0),
            func.coalesce(func.sum(Enrichment.input_tokens), 0),
            func.coalesce(func.sum(Enrichment.output_tokens), 0),
        )
    ).one()

    # Enriched articles minus unique LLM calls = enrichments served from cache
    # (same story via multiple feeds).
    cache_hits = max(enriched_articles - llm_calls, 0)
    cache_hit_rate = cache_hits / enriched_articles if enriched_articles else 0.0

    dlq_unresolved = db.execute(
        select(func.count()).select_from(DeadLetter).where(~DeadLetter.resolved)
    ).scalar_one()

    # pgvector table only exists on Postgres (unit tests run on SQLite)
    embeddings_total = 0
    if db.get_bind().dialect.name == "postgresql":
        from app.models import Embedding

        embeddings_total = db.execute(select(func.count()).select_from(Embedding)).scalar_one()

    return {
        "articles_total": sum(by_status.values()),
        "articles_by_status": by_status,
        "feeds_total": db.execute(select(func.count()).select_from(Feed)).scalar_one(),
        "llm": {
            "calls": llm_calls,
            "input_tokens": int(total_in),
            "output_tokens": int(total_out),
            "cost_usd_total": round(float(total_cost), 6),
            "cost_usd_today": round(spend_today_usd(db), 6),
            "cache_hits": cache_hits,
            "cache_hit_rate": round(cache_hit_rate, 4),
        },
        "embeddings_total": embeddings_total,
        "dlq_unresolved": dlq_unresolved,
    }


@router.get("/dlq")
def dlq(db: Session = Depends(get_db), limit: int = 50) -> list[dict]:
    rows = (
        db.execute(
            select(DeadLetter)
            .where(~DeadLetter.resolved)
            .order_by(DeadLetter.id.desc())
            .limit(limit)
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": d.id,
            "task_name": d.task_name,
            "payload": d.payload,
            "error": d.error,
            "created_at": d.created_at,
        }
        for d in rows
    ]
