from celery import Celery

from app.config import get_settings

settings = get_settings()

celery = Celery(
    "easynews",
    broker=settings.redis_url,
    include=["app.tasks.ingest_tasks", "app.tasks.enrich_tasks", "app.tasks.embed_tasks"],
)

celery.conf.update(
    timezone="UTC",
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_ignore_result=True,  # results live in Postgres, not the broker
    broker_connection_retry_on_startup=True,
)

celery.conf.beat_schedule = {
    "poll-all-feeds": {
        "task": "app.tasks.ingest_tasks.poll_all_feeds",
        "schedule": settings.poll_interval_seconds,
    },
    # Sweep for fetched-but-unenriched articles: covers dropped tasks and
    # articles parked by the daily budget breaker.
    "enrich-pending": {
        "task": "app.tasks.enrich_tasks.enrich_pending",
        "schedule": 600,
    },
    # Batched embedding of enriched content for semantic search.
    "embed-pending": {
        "task": "app.tasks.embed_tasks.embed_pending",
        "schedule": 600,
    },
}
