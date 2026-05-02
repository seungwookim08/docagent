"""
DocAgent Configuration — Pydantic Settings

All configuration is loaded from environment variables with sensible defaults
for local development. In production, these come from K8s ConfigMaps/Secrets.
"""

from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    # ── Application ──
    app_name: str = "DocAgent"
    app_version: str = "0.1.0"
    debug: bool = False
    log_level: str = "INFO"

    # ── Database ──
    database_url: str = Field(
        default="postgresql://docagent:docagent_dev_2024@localhost:5433/docagent",
        description="PostgreSQL connection string",
    )

    # ── Embedding ──
    embedding_provider: str = Field(
        default="mock",
        description="Embedding provider: 'openai' or 'mock'",
    )
    openai_api_key: str = Field(
        default="",
        description="OpenAI API key (required if embedding_provider='openai')",
    )
    embedding_model: str = Field(
        default="text-embedding-3-small",
        description="OpenAI embedding model name",
    )
    embedding_dimensions: int = Field(
        default=1536,
        description="Embedding vector dimensions",
    )

    # ── Document Processing ──
    chunk_size: int = Field(default=512, description="Target tokens per chunk")
    chunk_overlap: int = Field(default=64, description="Overlap tokens between chunks")
    max_file_size_mb: int = Field(default=50, description="Maximum upload file size in MB")

    # ── Agent Safety ──
    agent_query_timeout_seconds: int = Field(default=10, description="Max query execution time")
    agent_max_results: int = Field(default=100, description="Max rows returned per agent query")

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
