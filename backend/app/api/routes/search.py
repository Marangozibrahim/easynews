from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from app.api.deps import get_db
from app.config import get_settings
from app.enrich.embeddings import EmbeddingError, VoyageEmbedder
from app.search.service import search_articles

router = APIRouter(prefix="/search", tags=["search"])


@router.get("")
def search(
    q: str = Query(min_length=2, max_length=500),
    limit: int = Query(default=20, le=100),
    db: Session = Depends(get_db),
) -> list[dict]:
    if not get_settings().voyage_api_key:
        raise HTTPException(
            status_code=503,
            detail="semantic search disabled: EASYNEWS_VOYAGE_API_KEY not configured",
        )
    try:
        return search_articles(db, VoyageEmbedder(), q, limit=limit)
    except EmbeddingError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
