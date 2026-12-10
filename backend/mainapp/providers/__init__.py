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
from .map import (
    AmapMapProvider,
    MapProvider,
    MockMapProvider,
    get_map_provider,
    haversine_m,
)


def provider_summary() -> dict:
    if settings.PROVIDER_MODE == "mock":
        return {
            name: {"mode": "mock", "healthy": True}
            for name in ("llm", "embedding", "map", "content")
        }

    modes = {
        "llm": settings.LLM_PROVIDER,
        "embedding": settings.EMBEDDING_PROVIDER,
        "map": settings.MAP_PROVIDER,
        "content": settings.CONTENT_PROVIDER,
    }
    summary = {
        name: {"mode": mode, "healthy": mode == "mock"}
        for name, mode in modes.items()
    }
    summary["map"]["healthy"] = settings.MAP_PROVIDER == "mock" or (
        settings.MAP_PROVIDER == "amap" and bool(settings.AMAP_WEB_KEY)
    )
    return summary


__all__ = [
    "ContentProvider",
    "ContentRecord",
    "AmapMapProvider",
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
