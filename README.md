# easynews

Event-driven news pipeline: ingests articles from RSS/Atom feeds around the clock,
deduplicates them, extracts full text, and enriches every article with an LLM —
classification, summarization, entity extraction, sentiment — served through a query
API with cost and cache observability built in.

> **Status: phase 2 of 3.** Ingestion + LLM enrichment live: scheduled polling, dedup
> gate, full-text extraction, Claude Haiku enrichment with structured outputs, content-hash
> LLM cache, daily budget circuit breaker, query/trends/metrics API, retry + dead-letter
> queue. Next: pgvector semantic search + React dashboard.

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
      │                          enrich_article ── Claude Haiku, structured outputs
      │                                │  content-hash cache · daily budget breaker
      │                                ▼
      │                    ┌── Postgres (articles, enrichments, feeds, dead_letters)
      │                    │
      ▼                    ▼
   Redis (broker)     FastAPI ── /articles · /trends · /metrics · /feeds/health · /dlq
```

Coming: pgvector semantic search, React dashboard.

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

8. **Claude Haiku + structured outputs over a bigger model + manual JSON retries.**
   Classification/summarization/NER are bounded tasks; the structured-outputs API
   constrains generation to the Pydantic schema, so schema-invalid responses are the
   rare case (one in-client retry) instead of the design center. ~10x cheaper than a
   frontier model. *Revisit:* if quality spot-checks against a larger model show gaps.

9. **The enrichment table IS the LLM cache.** Enrichments are keyed by content hash,
   not article id — the same story arriving via two feeds costs one LLM call, and the
   cache hit rate is a first-class `/metrics` number. *Cost:* exact-hash misses
   near-duplicates; semantic dedup via embeddings is the week-3 upgrade path.

10. **Daily budget circuit breaker parks work instead of failing it.** When today's
    LLM spend hits the cap, articles stay at `fetched` and a periodic sweep re-enqueues
    them after the UTC day rolls over. Spend can never run away; nothing is lost.

11. **Enrichment is optional at runtime.** No API key → pipeline still ingests and
    extracts; articles queue up at `fetched` until a key appears. Local dev and demos
    don't require spending money.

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
