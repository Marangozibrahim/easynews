# easynews

Event-driven news pipeline: ingests articles from RSS/Atom feeds around the clock,
deduplicates them, extracts full text, and (soon) enriches every article with an LLM —
classification, summarization, entity extraction — served through a search API and dashboard.

> **Status: week 1 of 3.** Ingestion pipeline live: scheduled polling, dedup gate,
> full-text extraction, retry + dead-letter queue. LLM enrichment and query API next.

## Architecture

```
RSS/Atom feeds (EN + TR)
      │
      ▼
Celery Beat ── poll_all_feeds ──► poll_feed (per feed, failures isolated)
      │                                │  conditional GET (ETag/Last-Modified)
      │                                ▼
      │                          dedup gate ── normalized-URL hash, DB unique constraint
      │                                │
      │                                ▼ (new articles only)
      │                          process_article ── full-text extraction (trafilatura)
      │                                │  retries w/ exponential backoff
      │                                ▼
      │                    ┌── Postgres (articles, feeds, dead_letters)
      │                    │
      ▼                    ▼
   Redis (broker)     FastAPI ── /health, /feeds/health, /stats
```

Coming: LLM enrichment (Claude Haiku, structured output), pgvector semantic search,
React dashboard.

## Run it

```bash
cp .env.example .env
docker compose up -d --build
docker compose exec api python -m app.seeds   # load the starter feed set
curl localhost:8000/feeds/health
```

Local dev (host Python against dockerized Postgres/Redis):

```bash
docker compose up -d db redis
cd backend
pip install -e ".[dev]"
alembic upgrade head
python -m app.seeds
pytest
```

## Design decisions & trade-offs

Filled in as they are actually made — each entry: what I chose, why, what it cost,
when I'd revisit.

1. **Celery + Redis over Kafka.** Hundreds-to-thousands of articles/day is far below
   Kafka territory; Redis is already in the stack, Kafka adds broker ops for zero benefit
   at this scale. *Cost:* no replay/event-log semantics — at-least-once via late acks
   instead. *Revisit:* sustained >100k events/day or multiple consumer services.

2. **Polling with conditional GET over streaming.** RSS has no push; the poll interval is
   the freshness/cost knob. ETag/If-Modified-Since means unchanged feeds cost one 304.
   *Cost:* feeds re-serve old items — which forced a proper idempotency layer (below).

3. **Dedup enforced by the database, not the application.** The unique constraint on the
   normalized-URL hash is the gate; the app-level check is just an optimization. Concurrent
   workers can't race past it — `IntegrityError` on the race is expected and handled.
   *Cost:* URL normalization edge cases (tracking params list is curated, not exhaustive).

4. **Task logic lives in plain functions, tasks stay thin.** `app/ingest/service.py` takes a
   `Session` and dataclasses; Celery tasks only orchestrate. Unit tests run on in-memory
   SQLite with zero broker or HTTP mocking. *Cost:* Postgres-specific behavior needs
   separate integration tests.

5. **DLQ in Postgres, Redis stays a dumb broker.** Failed tasks need querying, inspection
   and retry-from-UI — relational fits; the broker stays disposable.

6. **Feed-summary fallback for paywalled sources.** No gray-zone paywall scraping; the
   `content_source` flag (`scraped` vs `feed`) keeps data quality honest downstream.

7. **pgvector image from day 1, extension used in week 3.** Avoids an image swap +
   dump/restore on a live database later; costs nothing now.

## Repo layout

```
backend/
  app/
    ingest/     fetching, parsing, dedup, extraction (pure logic, no Celery)
    tasks/      Celery app + thin task wrappers
    api/        FastAPI surface
    models/     SQLAlchemy models
  alembic/      migrations
  tests/        unit tests + feed fixtures (RSS2, Atom, broken XML)
frontend/       React dashboard (week 3)
```
