"""Voyage AI embedding client.

Anthropic has no embeddings endpoint; Voyage is their recommended provider.
The REST surface is one POST, so plain httpx beats an SDK dependency. The
transport is injectable for tests.
"""

import httpx

from app.config import get_settings

VOYAGE_URL = "https://api.voyageai.com/v1/embeddings"


class EmbeddingError(Exception):
    """Embedding request failed. Retryable at the task layer."""


class VoyageEmbedder:
    def __init__(self, transport: httpx.BaseTransport | None = None):
        settings = get_settings()
        self._api_key = settings.voyage_api_key
        self._model = settings.embed_model
        self._client = httpx.Client(transport=transport, timeout=settings.http_timeout_seconds)

    def _embed(self, texts: list[str], input_type: str) -> list[list[float]]:
        try:
            response = self._client.post(
                VOYAGE_URL,
                headers={"Authorization": f"Bearer {self._api_key}"},
                json={"input": texts, "model": self._model, "input_type": input_type},
            )
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise EmbeddingError(f"voyage embeddings request failed: {exc}") from exc

        data = response.json()["data"]
        # The API documents index-ordered results; sort defensively so a
        # reordering can never silently mismatch embeddings to articles.
        return [item["embedding"] for item in sorted(data, key=lambda d: d["index"])]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return self._embed(texts, input_type="document")

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text], input_type="query")[0]
