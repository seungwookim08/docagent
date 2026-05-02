"""
Embedding generation — supports OpenAI and mock providers.

The mock provider generates deterministic pseudo-random vectors for demo/testing.
Switch to OpenAI by setting EMBEDDING_PROVIDER=openai and providing OPENAI_API_KEY.

Design: The embedding interface is provider-agnostic, so we can swap in
local models (e.g., sentence-transformers) or other APIs without touching
the rest of the codebase.
"""

import hashlib
import struct
import logging
from typing import Protocol

import tiktoken

from app.config import settings

logger = logging.getLogger(__name__)


class EmbeddingProvider(Protocol):
    """Protocol for embedding providers."""
    def embed(self, texts: list[str]) -> list[list[float]]: ...
    def embed_single(self, text: str) -> list[float]: ...


class MockEmbeddingProvider:
    """
    Generates deterministic pseudo-random embeddings based on text hash.

    Same text always produces the same vector, making it suitable for
    testing and demo purposes. Vectors are normalized to unit length.
    """
    def __init__(self, dimensions: int = 1536):
        self.dimensions = dimensions

    def embed(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_single(text) for text in texts]

    def embed_single(self, text: str) -> list[float]:
        # Generate deterministic vector from text hash
        # Use integer bytes (not float unpack) to avoid NaN/Inf
        text_hash = hashlib.sha256(text.encode()).digest()
        seed_bytes = text_hash
        while len(seed_bytes) < self.dimensions * 2:
            seed_bytes += hashlib.sha256(seed_bytes).digest()

        # Convert pairs of bytes to floats in [-1, 1]
        raw = []
        for i in range(self.dimensions):
            # Use 2 bytes → 0..65535 → map to [-1, 1]
            val = (seed_bytes[i * 2] << 8 | seed_bytes[i * 2 + 1]) / 32767.5 - 1.0
            raw.append(val)

        # L2 normalize
        magnitude = sum(x**2 for x in raw) ** 0.5
        if magnitude > 0:
            raw = [x / magnitude for x in raw]

        return raw


class OpenAIEmbeddingProvider:
    """
    Generates embeddings using OpenAI's API.

    Uses batch processing for efficiency — OpenAI supports up to 2048
    texts per request with text-embedding-3-small.
    """
    def __init__(self):
        from openai import OpenAI
        self.client = OpenAI(api_key=settings.openai_api_key)
        self.model = settings.embedding_model

    def embed(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []

        # OpenAI batch limit is 2048
        batch_size = 2048
        all_embeddings = []

        for i in range(0, len(texts), batch_size):
            batch = texts[i:i + batch_size]
            response = self.client.embeddings.create(
                model=self.model,
                input=batch,
                dimensions=settings.embedding_dimensions,
            )
            batch_embeddings = [item.embedding for item in response.data]
            all_embeddings.extend(batch_embeddings)

        return all_embeddings

    def embed_single(self, text: str) -> list[float]:
        return self.embed([text])[0]


def get_embedding_provider() -> EmbeddingProvider:
    """Factory function to get the configured embedding provider."""
    if settings.embedding_provider == "openai":
        if not settings.openai_api_key:
            logger.warning("OpenAI API key not set, falling back to mock embeddings")
            return MockEmbeddingProvider(settings.embedding_dimensions)
        logger.info("Using OpenAI embedding provider")
        return OpenAIEmbeddingProvider()
    else:
        logger.info("Using mock embedding provider")
        return MockEmbeddingProvider(settings.embedding_dimensions)


def count_tokens(text: str, model: str = "cl100k_base") -> int:
    """Count tokens in text using tiktoken."""
    try:
        enc = tiktoken.get_encoding(model)
        return len(enc.encode(text))
    except Exception:
        # Fallback: rough estimate
        return len(text) // 4
