from collections import Counter
from datetime import timedelta

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.models import Article, Enrichment
from app.models.base import utcnow

router = APIRouter(prefix="/trends", tags=["trends"])


@router.get("")
def trends(db: Session = Depends(get_db), days: int = Query(default=1, ge=1, le=30)) -> dict:
    since = utcnow() - timedelta(days=days)

    category_counts = dict(
        db.execute(
            select(Enrichment.category, func.count(Article.id))
            .join(Article, Article.content_hash == Enrichment.content_hash)
            .where(Article.fetched_at >= since)
            .group_by(Enrichment.category)
        ).all()
    )

    # Entity aggregation happens in Python: entities live in a JSON column and
    # the window is small (one query, bounded rows). Revisit with jsonb ops if
    # windows grow.
    entity_counter: Counter[tuple[str, str]] = Counter()
    rows = db.execute(
        select(Enrichment.entities)
        .join(Article, Article.content_hash == Enrichment.content_hash)
        .where(Article.fetched_at >= since)
    ).scalars()
    for entities in rows:
        for entity in entities:
            entity_counter[(entity["name"], entity["type"])] += 1

    top_entities = [
        {"name": name, "type": type_, "count": count}
        for (name, type_), count in entity_counter.most_common(20)
    ]
    return {"days": days, "categories": category_counts, "top_entities": top_entities}
