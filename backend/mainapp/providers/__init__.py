from django.conf import settings

from .base import (
    ContentRecord,
    GeoPoint,
    PoiRecord,
    ProviderError,
    ProviderTimeout,
    ProviderUnavailable,
)
from .content import ContentProvider, MockContentProvider, get_content_provider
from .embedding import EmbeddingProvider, MockEmbeddingProvider, get_embedding_provider
from .llm import LLMProvider, MockLLMProvider, get_llm_provider
from .map import MapProvider, MockMapProvider, get_map_provider, haversine_m


def provider_summary() -> dict:
    if settings.PROVIDER_MODE == "mock":
        return {
            name: {"mode": "mock", "healthy": True}
            for name in ("llm", "embedding", "map", "content")
        }

    return {
        "llm": {"mode": settings.LLM_PROVIDER, "healthy": False},
        "embedding": {"mode": settings.EMBEDDING_PROVIDER, "healthy": False},
        "map": {"mode": settings.MAP_PROVIDER, "healthy": False},
        "content": {"mode": settings.CONTENT_PROVIDER, "healthy": False},
    }


__all__ = [
    "ContentProvider",
    "ContentRecord",
    "EmbeddingProvider",
    "GeoPoint",
    "LLMProvider",
    "MapProvider",
    "MockContentProvider",
    "MockEmbeddingProvider",
    "MockLLMProvider",
    "MockMapProvider",
    "PoiRecord",
    "ProviderError",
    "ProviderTimeout",
    "ProviderUnavailable",
    "get_content_provider",
    "get_embedding_provider",
    "get_llm_provider",
    "get_map_provider",
    "haversine_m",
    "provider_summary",
]
