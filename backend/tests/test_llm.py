from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

from app.enrich.llm import EnrichmentError, LLMEnricher, _cost_usd
from app.enrich.schemas import EnrichmentResult

RESULT = EnrichmentResult(
    category="world",
    summary="Something happened. Details followed.",
    sentiment="neutral",
    entities=[],
)


def response(parsed, input_tokens=1000, output_tokens=100, stop_reason="end_turn"):
    return SimpleNamespace(
        parsed_output=parsed,
        stop_reason=stop_reason,
        usage=SimpleNamespace(input_tokens=input_tokens, output_tokens=output_tokens),
    )


def make_enricher(responses):
    client = MagicMock()
    client.messages.parse.side_effect = responses
    return LLMEnricher(client=client), client


class TestCost:
    def test_haiku_pricing(self):
        # 1M input at $1 + 1M output at $5
        assert _cost_usd("claude-haiku-4-5", 1_000_000, 1_000_000) == 6.0

    def test_small_call(self):
        assert _cost_usd("claude-haiku-4-5", 2000, 200) == pytest.approx(0.003)


class TestEnrich:
    def test_success_first_try(self):
        enricher, client = make_enricher([response(RESULT)])
        outcome = enricher.enrich(title="T", content="body")
        assert outcome.result.category == "world"
        assert outcome.input_tokens == 1000
        assert outcome.cost_usd == pytest.approx(_cost_usd("claude-haiku-4-5", 1000, 100))
        assert client.messages.parse.call_count == 1

    def test_retries_once_on_unusable_output_and_sums_usage(self):
        enricher, client = make_enricher(
            [response(None, stop_reason="max_tokens"), response(RESULT)]
        )
        outcome = enricher.enrich(title="T", content="body")
        assert client.messages.parse.call_count == 2
        assert outcome.input_tokens == 2000  # both attempts accounted

    def test_raises_after_two_failures(self):
        enricher, _ = make_enricher([response(None), response(None)])
        with pytest.raises(EnrichmentError):
            enricher.enrich(title="T", content="body")

    def test_truncates_long_content(self):
        enricher, client = make_enricher([response(RESULT)])
        enricher.enrich(title="T", content="x" * 50_000)
        sent = client.messages.parse.call_args.kwargs["messages"][0]["content"]
        assert len(sent) < 10_000
