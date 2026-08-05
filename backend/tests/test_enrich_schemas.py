import pytest
from pydantic import ValidationError

from app.enrich.schemas import EnrichmentResult

VALID = {
    "category": "tech",
    "summary": "A thing happened. It matters.",
    "sentiment": "neutral",
    "entities": [{"name": "Anthropic", "type": "organization"}],
}


class TestEnrichmentResult:
    def test_valid_payload_parses(self):
        result = EnrichmentResult.model_validate(VALID)
        assert result.category == "tech"
        assert result.entities[0].name == "Anthropic"

    def test_unknown_category_rejected(self):
        with pytest.raises(ValidationError):
            EnrichmentResult.model_validate({**VALID, "category": "gossip"})

    def test_unknown_sentiment_rejected(self):
        with pytest.raises(ValidationError):
            EnrichmentResult.model_validate({**VALID, "sentiment": "angry"})

    def test_unknown_entity_type_rejected(self):
        with pytest.raises(ValidationError):
            EnrichmentResult.model_validate(
                {**VALID, "entities": [{"name": "X", "type": "spaceship"}]}
            )

    def test_too_many_entities_rejected(self):
        entities = [{"name": f"E{i}", "type": "other"} for i in range(11)]
        with pytest.raises(ValidationError):
            EnrichmentResult.model_validate({**VALID, "entities": entities})

    def test_missing_field_rejected(self):
        payload = {k: v for k, v in VALID.items() if k != "summary"}
        with pytest.raises(ValidationError):
            EnrichmentResult.model_validate(payload)
