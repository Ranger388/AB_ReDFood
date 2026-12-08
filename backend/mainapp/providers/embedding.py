import hashlib
import math
from collections.abc import Sequence
from typing import Protocol

from django.conf import settings

from .base import ProviderUnavailable


class EmbeddingProvider(Protocol):
    name: str
    dimension: int

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        ...


class MockEmbeddingProvider:
    name = "mock"

    def __init__(self, dimension: int | None = None):
        self.dimension = dimension or settings.EMBEDDING_DIM

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        return [self._vector(text) for text in texts]

    def _vector(self, text: str) -> list[float]:
        seed = hashlib.sha256(text.encode("utf-8")).digest()
        values: list[float] = []
        counter = 0
        while len(values) < self.dimension:
            block = hashlib.sha256(
                seed + counter.to_bytes(4, "big")
            ).digest()
            values.extend((byte / 127.5) - 1.0 for byte in block)
            counter += 1

        values = values[: self.dimension]
        norm = math.sqrt(sum(value * value for value in values)) or 1.0
        return [round(value / norm, 8) for value in values]


def get_embedding_provider() -> EmbeddingProvider:
    if settings.PROVIDER_MODE == "mock" or settings.EMBEDDING_PROVIDER == "mock":
        return MockEmbeddingProvider()
    raise ProviderUnavailable("真实 Embedding Provider 尚未配置", provider="embedding")
