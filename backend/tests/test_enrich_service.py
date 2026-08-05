import pytest

from app.enrich.llm import EnrichmentOutcome
from app.enrich.schemas import EnrichmentResult
from app.enrich.service import DailyBudgetExceeded, enrich_article, spend_today_usd
from app.models import Article, ArticleStatus, Enrichment


class StubEnricher:
    def __init__(self, cost_usd: float = 0.001):
        self.calls = 0
        self.cost_usd = cost_usd

    def enrich(self, *, title, content):
        self.calls += 1
        return EnrichmentOutcome(
            result=EnrichmentResult(
                category="tech",
                summary="Two sentences. Right here.",
                sentiment="neutral",
                entities=[{"name": "ACME", "type": "organization"}],
            ),
            model="claude-haiku-4-5",
            input_tokens=1000,
            output_tokens=100,
            cost_usd=self.cost_usd,
        )


def make_article(session, feed, *, status=ArticleStatus.FETCHED, content_hash="h1", url_hash=None):
    article = Article(
        feed_id=feed.id,
        url=f"https://ex.com/{content_hash}",
        url_hash=url_hash or f"u-{content_hash}",
        title="Title",
        content="body",
        content_hash=content_hash,
        status=status,
    )
    session.add(article)
    session.flush()
    return article


class TestEnrichArticle:
    def test_enriches_and_records_usage(self, session, feed):
        article = make_article(session, feed)
        enricher = StubEnricher()

        assert enrich_article(session, article.id, enricher) == "enriched"
        assert article.status == ArticleStatus.ENRICHED
        assert enricher.calls == 1

        row = session.query(Enrichment).one()
        assert row.content_hash == "h1"
        assert row.category == "tech"
        assert spend_today_usd(session) == pytest.approx(0.001)

    def test_cache_hit_skips_llm_call(self, session, feed):
        # Same story syndicated at two URLs — identical content, distinct URLs
        first = make_article(session, feed, content_hash="same", url_hash="url-a")
        second = make_article(session, feed, content_hash="same", url_hash="url-b")
        enricher = StubEnricher()

        assert enrich_article(session, first.id, enricher) == "enriched"
        assert enrich_article(session, second.id, enricher) == "cache_hit"
        assert enricher.calls == 1
        assert second.status == ArticleStatus.ENRICHED

    def test_budget_breaker_trips(self, session, feed, monkeypatch):
        from app.config import get_settings

        monkeypatch.setattr(get_settings(), "daily_budget_usd", 0.005)
        enricher = StubEnricher(cost_usd=0.005)

        first = make_article(session, feed, content_hash="a")
        assert enrich_article(session, first.id, enricher) == "enriched"

        second = make_article(session, feed, content_hash="b")
        with pytest.raises(DailyBudgetExceeded):
            enrich_article(session, second.id, enricher)
        # Parked, not failed — the beat sweep retries it after day rollover
        assert second.status == ArticleStatus.FETCHED

    def test_skips_pending_article(self, session, feed):
        article = make_article(session, feed, status=ArticleStatus.PENDING)
        enricher = StubEnricher()
        assert enrich_article(session, article.id, enricher) == "not_ready"
        assert enricher.calls == 0

    def test_missing_article(self, session):
        assert enrich_article(session, 99999, StubEnricher()) == "missing"
