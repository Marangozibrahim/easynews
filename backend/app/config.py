from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="EASYNEWS_", env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://easynews:easynews@localhost:5432/easynews"
    redis_url: str = "redis://localhost:6379/0"

    poll_interval_seconds: int = 900
    http_timeout_seconds: float = 20.0
    user_agent: str = "easynews/0.1 (RSS aggregator; personal project)"

    # process_article retry policy
    article_max_retries: int = 3
    article_retry_backoff_max: int = 600

    # LLM enrichment
    anthropic_api_key: str | None = None
    enrich_model: str = "claude-haiku-4-5"
    enrich_max_chars: int = 8000  # caps input tokens per article
    enrich_batch_size: int = 50  # per beat sweep
    daily_budget_usd: float = 1.0  # circuit breaker on LLM spend

    # Embeddings / semantic search (Voyage AI)
    voyage_api_key: str | None = None
    embed_model: str = "voyage-3.5-lite"
    embed_dim: int = 1024  # must match the vector column in migration 0003
    embed_batch_size: int = 64

    # API
    cors_origins: list[str] = ["*"]


@lru_cache
def get_settings() -> Settings:
    return Settings()
