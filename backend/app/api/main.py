"""Minimal API surface for week 1: liveness + feed health.

Query/search/trends routes arrive with enrichment in week 2.
"""

from collections.abc import Iterator

from fastapi import Depends, FastAPI
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db import get_session_factory
from app.models import Article, Feed

app = FastAPI(title="easynews", version="0.1.0")


def get_db() -> Iterator[Session]:
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/feeds/health")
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


@app.get("/stats")
def stats(db: Session = Depends(get_db)) -> dict:
    by_status = dict(
        db.execute(select(Article.status, func.count()).group_by(Article.status)).all()
    )
    return {
        "articles_total": sum(by_status.values()),
        "articles_by_status": by_status,
        "feeds_total": db.execute(select(func.count()).select_from(Feed)).scalar_one(),
    }
