import pytest
from fastapi.testclient import TestClient

from app.api.deps import get_db
from app.api.main import app
from app.models import Article, ArticleStatus, Enrichment


@pytest.fixture
def client(session):
    app.dependency_overrides[get_db] = lambda: session
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def seeded(session, feed):
    articles = []
    for i, (category, lang) in enumerate([("tech", "en"), ("world", "en"), ("tech", "tr")]):
        article = Article(
            feed_id=feed.id,
            url=f"https://ex.com/{i}",
            url_hash=f"u{i}",
            title=f"Article {i}",
            content="body",
            content_hash=f"c{i}",
            lang=lang,
            status=ArticleStatus.ENRICHED,
        )
        session.add(article)
        session.add(
            Enrichment(
                content_hash=f"c{i}",
                category=category,
                summary="S. S.",
                sentiment="neutral",
                entities=[{"name": "ACME", "type": "organization"}],
                model="claude-haiku-4-5",
                input_tokens=1000,
                output_tokens=100,
                cost_usd=0.0015,
            )
        )
        articles.append(article)
    session.flush()
    return articles


class TestArticles:
    def test_list_returns_enriched_fields(self, client, seeded):
        data = client.get("/articles").json()
        assert len(data) == 3
        assert data[0]["summary"] == "S. S."
        assert data[0]["feed"] == "Example"

    def test_category_filter(self, client, seeded):
        data = client.get("/articles", params={"category": "tech"}).json()
        assert len(data) == 2
        assert all(a["category"] == "tech" for a in data)

    def test_lang_filter(self, client, seeded):
        data = client.get("/articles", params={"lang": "tr"}).json()
        assert len(data) == 1

    def test_detail_includes_content(self, client, seeded):
        data = client.get(f"/articles/{seeded[0].id}").json()
        assert data["content"] == "body"

    def test_detail_404(self, client, seeded):
        assert client.get("/articles/99999").status_code == 404


class TestOps:
    def test_health(self, client):
        assert client.get("/health").json() == {"status": "ok"}

    def test_metrics_shape(self, client, seeded):
        data = client.get("/metrics").json()
        assert data["articles_total"] == 3
        assert data["articles_by_status"]["enriched"] == 3
        assert data["llm"]["calls"] == 3
        assert data["llm"]["cost_usd_total"] == pytest.approx(0.0045)
        assert data["dlq_unresolved"] == 0

    def test_feeds_health(self, client, feed):
        data = client.get("/feeds/health").json()
        assert data[0]["name"] == "Example"


class TestTrends:
    def test_trends_aggregates(self, client, seeded):
        data = client.get("/trends", params={"days": 7}).json()
        assert data["categories"] == {"tech": 2, "world": 1}
        assert data["top_entities"][0] == {
            "name": "ACME",
            "type": "organization",
            "count": 3,
        }
