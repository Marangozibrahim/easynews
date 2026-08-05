"""Feed fetching and parsing.

Split deliberately: `parse_feed` is pure (bytes in, entries out) so tests
run against fixture files with zero HTTP mocking; `fetch_feed` owns the
network concerns (timeouts, conditional GET).
"""

from calendar import timegm
from dataclasses import dataclass, field
from datetime import UTC, datetime

import feedparser
import httpx

from app.config import get_settings


class FeedFetchError(Exception):
    """Network / HTTP-level failure while fetching a feed."""


class FeedParseError(Exception):
    """Response body could not be parsed as RSS/Atom."""


@dataclass(frozen=True)
class FeedEntry:
    url: str
    title: str
    summary: str | None = None
    published_at: datetime | None = None


@dataclass(frozen=True)
class FetchResult:
    not_modified: bool = False
    entries: list[FeedEntry] = field(default_factory=list)
    etag: str | None = None
    last_modified: str | None = None


def parse_feed(data: bytes) -> list[FeedEntry]:
    parsed = feedparser.parse(data)
    if parsed.bozo and not parsed.entries:
        raise FeedParseError(f"unparseable feed: {parsed.bozo_exception}")

    entries: list[FeedEntry] = []
    for entry in parsed.entries:
        link = entry.get("link")
        title = (entry.get("title") or "").strip()
        if not link or not title:
            continue  # unusable entry; skip rather than fail the whole feed

        published = entry.get("published_parsed") or entry.get("updated_parsed")
        published_at = datetime.fromtimestamp(timegm(published), tz=UTC) if published else None
        entries.append(
            FeedEntry(
                url=link,
                title=title,
                summary=(entry.get("summary") or None),
                published_at=published_at,
            )
        )
    return entries


def fetch_feed(
    url: str,
    *,
    etag: str | None = None,
    last_modified: str | None = None,
) -> FetchResult:
    settings = get_settings()
    headers = {"User-Agent": settings.user_agent}
    if etag:
        headers["If-None-Match"] = etag
    if last_modified:
        headers["If-Modified-Since"] = last_modified

    try:
        response = httpx.get(
            url,
            headers=headers,
            timeout=settings.http_timeout_seconds,
            follow_redirects=True,
        )
    except httpx.HTTPError as exc:
        raise FeedFetchError(f"GET {url} failed: {exc}") from exc

    if response.status_code == 304:
        return FetchResult(not_modified=True, etag=etag, last_modified=last_modified)
    if response.status_code >= 400:
        raise FeedFetchError(f"GET {url} returned {response.status_code}")

    return FetchResult(
        entries=parse_feed(response.content),
        etag=response.headers.get("ETag"),
        last_modified=response.headers.get("Last-Modified"),
    )
