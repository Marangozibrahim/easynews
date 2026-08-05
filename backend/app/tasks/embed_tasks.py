import logging

from app.config import get_settings
from app.db import session_scope
from app.enrich.embeddings import EmbeddingError, VoyageEmbedder
from app.search.service import embed_batch, pending_embeddings
from app.tasks.base import DeadLetterTask
from app.tasks.celery_app import celery

logger = logging.getLogger(__name__)
settings = get_settings()

_missing_key_warned = False


def _embeddings_enabled() -> bool:
    global _missing_key_warned
    if settings.voyage_api_key:
        return True
    if not _missing_key_warned:
        logger.warning("EASYNEWS_VOYAGE_API_KEY not set — semantic search disabled")
        _missing_key_warned = True
    return False


@celery.task(
    base=DeadLetterTask,
    bind=True,
    autoretry_for=(EmbeddingError,),
    retry_backoff=True,
    retry_backoff_max=600,
    retry_jitter=True,
    max_retries=3,
)
def embed_pending(self) -> int:
    """Beat sweep: embed enriched content in one batched provider call.

    Batch-only by design — no per-article task. A 10-minute sweep latency is
    invisible for search, and batching cuts API calls ~64x.
    """
    if not _embeddings_enabled():
        return 0
    embedder = VoyageEmbedder()
    with session_scope() as session:
        batch = pending_embeddings(session, settings.embed_batch_size)
        inserted = embed_batch(session, embedder, batch)
    if inserted:
        logger.info("embedded %s new items", inserted)
    return inserted
