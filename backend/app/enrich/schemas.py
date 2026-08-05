"""Pydantic schemas for LLM enrichment output.

These double as the structured-output contract sent to the model: the API
constrains generation to this schema, and the SDK validates the response
against it before we ever touch the data.
"""

from typing import Literal

from pydantic import BaseModel, Field

Category = Literal[
    "tech",
    "business",
    "politics",
    "world",
    "sports",
    "science",
    "health",
    "culture",
    "other",
]

Sentiment = Literal["positive", "neutral", "negative"]


class Entity(BaseModel):
    name: str = Field(description="Entity name as written in the article")
    type: Literal["person", "organization", "location", "other"]


class EnrichmentResult(BaseModel):
    category: Category = Field(description="Single best-fitting category")
    summary: str = Field(description="Two-sentence summary in the same language as the article")
    sentiment: Sentiment = Field(description="Overall tone of the article")
    entities: list[Entity] = Field(
        max_length=10, description="Most important named entities, up to 10"
    )
