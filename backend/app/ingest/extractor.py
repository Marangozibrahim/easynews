"""Full-text extraction from article pages.

Falls back to the feed-provided summary when extraction yields nothing
(paywalls, JS-only pages) — the `content_source` flag on Article keeps
that distinction honest downstream.
"""

from dataclasses import dataclass

import httpx
import trafilatura

from app.config import get_settings
from app.models import ContentSource


class ExtractionError(Exception):
    """Article page could not be fetched. Retryable."""


@dataclass(frozen=True)
class ExtractedContent:
    content: str | None
    source: str  # ContentSource.*


def extract_content(url: str, *, feed_summary: str | None = None) -> ExtractedContent:
    settings = get_settings()
    try:
        response = httpx.get(
            url,
            headers={"User-Agent": settings.user_agent},
            timeout=settings.http_timeout_seconds,
            follow_redirects=True,
        )
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise ExtractionError(f"GET {url} failed: {exc}") from exc

    text = trafilatura.extract(response.text, url=url)
    if text:
        return ExtractedContent(content=text, source=ContentSource.SCRAPED)
    return ExtractedContent(content=feed_summary, source=ContentSource.FEED)
