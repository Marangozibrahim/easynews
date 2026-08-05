# easynews

Event-driven news pipeline: ingests articles from RSS/Atom feeds around the clock,
deduplicates them, extracts full text, enriches every article with an LLM —
classification, bilingual summarization, entity extraction, sentiment — and serves it
all through a semantic-search API and React dashboard, with cost and cache
observability built in.

> **Status: feature-complete.** Scheduled polling → dedup gate → full-text extraction →
> Claude Haiku enrichment (structured outputs, content-hash LLM cache, daily budget
> circuit breaker) → Voyage embeddings → pgvector semantic search (HNSW), all with
> retries + a dead-letter queue, served by a FastAPI query layer and a React dashboard.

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
      │                          embed_pending ── Voyage voyage-3.5-lite, batched
      │                                │
      │                                ▼
      │                    ┌── Postgres + pgvector (articles, enrichments,
      │                    │        embeddings·HNSW, feeds, dead_letters)
      ▼                    ▼
   Redis (broker)     FastAPI ── /articles · /search · /trends · /metrics · /dlq
                           │
                           ▼
                      React dashboard (Feed · Search · Trends · Ops)
```

## Run it

```bash
cp .env.example .env        # add EASYNEWS_ANTHROPIC_API_KEY + EASYNEWS_VOYAGE_API_KEY
docker compose up -d --build
docker compose exec api python -m app.seeds   # load the starter feed set
curl localhost:8000/metrics
```

Both API keys are optional: without them the pipeline still ingests and extracts —
enrichment and search activate when the keys appear.

Dashboard:

```bash
cd frontend
npm install
npm run dev        # dev server against http://localhost:8000
npm run build      # production build (set VITE_API_URL for a remote API)
```

Local backend dev (host Python against dockerized Postgres/Redis):

```bash
docker compose up -d db redis
cd backend
pip install -e ".[dev]"
alembic upgrade head
python -m app.seeds
pytest
```

## Deploy

- **Backend:** any Docker host (built for a single small EC2 instance) — clone,
  `.env` with real credentials, `docker compose up -d`, seed once.
- **Dashboard:** static Vite build — Vercel/Netlify/anything. Set `VITE_API_URL`
  to the public API URL at build time; the API's `EASYNEWS_CORS_ORIGINS` accepts a
  JSON list to lock origins down.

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
    don't require spending money. The same pattern applies to embeddings.

12. **pgvector over a dedicated vector DB.** The corpus is tens of thousands of
    vectors — comfortably inside pgvector's range. One database means one backup story
    and free joins between vectors, enrichments and articles. *Revisit:* >1M vectors
    or degraded p95 search latency.

13. **HNSW over IVFFlat.** IVFFlat needs a training step on existing data — wrong fit
    for a table that starts empty and grows forever. HNSW builds incrementally and
    holds recall as rows accumulate. *Cost:* slower writes, more memory; irrelevant at
    this write rate.

14. **Batched embedding sweep, no per-article task.** Embeddings ride a 10-minute beat
    sweep that sends up to 64 texts per Voyage call — ~64x fewer API calls than
    per-article tasks, and nobody notices search lagging ingestion by minutes.
    *Cost:* not real-time; acceptable for news search.

15. **Embed title + LLM summary, not full article bodies.** The summary is already the
    semantic gist, compact and consistently bilingual — bodies would cost more tokens
    and embed noisier. *Cost:* nuance below the summary's level of detail isn't
    searchable. *Revisit:* chunked body embeddings if recall disappoints.

16. **Plain CSS + zero UI/chart libraries on the dashboard.** Four thin pages don't
    justify a component library; the bar charts are divs with widths. Keeps the bundle
    at ~76KB gzipped and the build trivial. *Revisit:* real charting needs (time
    series) → a chart lib earns its place.

## Repo layout

```
backend/
  app/
    ingest/     fetching, parsing, dedup, extraction (pure logic, no Celery)
    enrich/     Claude enrichment + Voyage embeddings clients, schemas
    search/     embedding pipeline + pgvector semantic search
    tasks/      Celery app + thin task wrappers
    api/        FastAPI routers (articles, search, trends, ops)
    models/     SQLAlchemy models
  alembic/      migrations (incl. pgvector extension + HNSW index)
  tests/        unit tests + feed fixtures (RSS2, Atom, broken XML)
frontend/       React + Vite dashboard (Feed · Search · Trends · Ops)
```
