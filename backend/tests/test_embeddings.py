import json

import httpx
import pytest

from app.enrich.embeddings import VOYAGE_URL, EmbeddingError, VoyageEmbedder
from app.search.service import embed_text_for


def make_embedder(handler):
    return VoyageEmbedder(transport=httpx.MockTransport(handler))


class TestVoyageEmbedder:
    def test_embed_documents_sends_batch_and_preserves_order(self):
        captured = {}

        def handler(request: httpx.Request) -> httpx.Response:
            captured["url"] = str(request.url)
            captured["body"] = json.loads(request.content)
            # Respond out of order on purpose — client must sort by index
            return httpx.Response(
                200,
                json={
                    "data": [
                        {"index": 1, "embedding": [0.2]},
                        {"index": 0, "embedding": [0.1]},
                    ],
                    "usage": {"total_tokens": 10},
                },
            )

        vectors = make_embedder(handler).embed_documents(["first", "second"])
        assert captured["url"] == VOYAGE_URL
        assert captured["body"]["input"] == ["first", "second"]
        assert captured["body"]["input_type"] == "document"
        assert vectors == [[0.1], [0.2]]

    def test_embed_query_uses_query_input_type(self):
        captured = {}

        def handler(request: httpx.Request) -> httpx.Response:
            captured["body"] = json.loads(request.content)
            return httpx.Response(200, json={"data": [{"index": 0, "embedding": [0.5]}]})

        vector = make_embedder(handler).embed_query("bitcoin news")
        assert captured["body"]["input_type"] == "query"
        assert vector == [0.5]

    def test_http_error_raises_embedding_error(self):
        def handler(request: httpx.Request) -> httpx.Response:
            return httpx.Response(429, json={"detail": "rate limited"})

        with pytest.raises(EmbeddingError):
            make_embedder(handler).embed_documents(["x"])


class TestEmbedText:
    def test_combines_title_and_summary(self):
        assert embed_text_for("Title", "Summary.") == "Title\nSummary."
