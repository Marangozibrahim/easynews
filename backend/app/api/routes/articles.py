from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models import Article, Enrichment, Feed

router = APIRouter(prefix="/articles", tags=["articles"])


def _serialize(article: Article, enrichment: Enrichment | None, feed_name: str) -> dict:
    data = {
        "id": article.id,
        "title": article.title,
        "url": article.url,
        "feed": feed_name,
        "lang": article.lang,
        "status": article.status,
        "content_source": article.content_source,
        "published_at": article.published_at,
        "fetched_at": article.fetched_at,
        "category": None,
        "summary": None,
        "sentiment": None,
        "entities": [],
    }
    if enrichment is not None:
        data.update(
            category=enrichment.category,
            summary=enrichment.summary,
            sentiment=enrichment.sentiment,
            entities=enrichment.entities,
        )
    return data


def _base_query():
    # Left joins: articles are listable before enrichment lands.
    return (
        select(Article, Enrichment, Feed.name)
        .join(Feed, Article.feed_id == Feed.id)
        .outerjoin(Enrichment, Article.content_hash == Enrichment.content_hash)
    )


@router.get("")
def list_articles(
    db: Session = Depends(get_db),
    category: str | None = None,
    lang: str | None = None,
    feed_id: int | None = None,
    status: str | None = None,
    since: datetime | None = None,
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0, ge=0),
) -> list[dict]:
    query = _base_query()
    if category:
        query = query.where(Enrichment.category == category)
    if lang:
        query = query.where(Article.lang == lang)
    if feed_id:
        query = query.where(Article.feed_id == feed_id)
    if status:
        query = query.where(Article.status == status)
    if since:
        query = query.where(Article.published_at >= since)

    rows = db.execute(
        query.order_by(Article.published_at.desc().nullslast(), Article.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return [_serialize(a, e, name) for a, e, name in rows]


@router.get("/{article_id}")
def get_article(article_id: int, db: Session = Depends(get_db)) -> dict:
    row = db.execute(_base_query().where(Article.id == article_id)).first()
    if row is None:
        raise HTTPException(status_code=404, detail="article not found")
    article, enrichment, feed_name = row
    data = _serialize(article, enrichment, feed_name)
    data["content"] = article.content
    return data
