"""Claude client for article enrichment.

The Anthropic client is injectable so unit tests run against a stub with no
network access. Transient API failures (429/5xx/connection) are the SDK's and
Celery's problem — this module only retries the rare case of a response that
passes the API but fails our schema.
"""

import logging
from dataclasses import dataclass

import anthropic

from app.config import get_settings
from app.enrich.schemas import EnrichmentResult

logger = logging.getLogger(__name__)

# USD per million tokens (input, output). Keyed by model so a model swap
# can't silently use stale pricing.
PRICING_PER_MTOK: dict[str, tuple[float, float]] = {
    "claude-haiku-4-5": (1.00, 5.00),
}

SYSTEM_PROMPT = """\
You analyze news articles. For each article, produce:
- category: the single best-fitting category
- summary: exactly two sentences, written in the SAME language as the article \
(Turkish articles get Turkish summaries, English articles get English summaries)
- sentiment: the overall tone of the events described
- entities: up to 10 of the most important people, organizations and locations, \
names spelled as written in the article

Base everything only on the article text. If the text is a short teaser \
(paywalled source), summarize what the teaser conveys without inventing details.\
"""


class EnrichmentError(Exception):
    """The model response could not be used after retrying."""


@dataclass(frozen=True)
class EnrichmentOutcome:
    result: EnrichmentResult
    model: str
    input_tokens: int
    output_tokens: int
    cost_usd: float


def _cost_usd(model: str, input_tokens: int, output_tokens: int) -> float:
    input_rate, output_rate = PRICING_PER_MTOK[model]
    return (input_tokens * input_rate + output_tokens * output_rate) / 1_000_000


class LLMEnricher:
    def __init__(self, client: anthropic.Anthropic | None = None):
        settings = get_settings()
        self._client = client or anthropic.Anthropic(api_key=settings.anthropic_api_key)
        self._model = settings.enrich_model
        self._max_chars = settings.enrich_max_chars

    def enrich(self, *, title: str, content: str | None) -> EnrichmentOutcome:
        text = (content or "").strip()[: self._max_chars]
        user_message = f"Title: {title}\n\nArticle text:\n{text or '(no body available)'}"

        input_tokens = output_tokens = 0
        # Structured outputs make malformed responses rare; one retry covers
        # the residual cases (refusal, truncation) before Celery-level retries.
        for attempt in range(2):
            response = self._client.messages.parse(
                model=self._model,
                max_tokens=1024,
                system=SYSTEM_PROMPT,
                messages=[{"role": "user", "content": user_message}],
                output_format=EnrichmentResult,
            )
            input_tokens += response.usage.input_tokens
            output_tokens += response.usage.output_tokens

            if response.parsed_output is not None:
                return EnrichmentOutcome(
                    result=response.parsed_output,
                    model=self._model,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                    cost_usd=_cost_usd(self._model, input_tokens, output_tokens),
                )
            logger.warning(
                "unusable enrichment response: stop_reason=%s attempt=%s",
                response.stop_reason,
                attempt,
            )

        raise EnrichmentError(f"no valid output after retry (model={self._model})")
