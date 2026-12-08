from typing import Protocol

from django.conf import settings

from .base import ProviderUnavailable


class LLMProvider(Protocol):
    name: str

    def generate(self, prompt: str, *, temperature: float = 0.2) -> str:
        ...


class MockLLMProvider:
    name = "mock"

    def generate(self, prompt: str, *, temperature: float = 0.2) -> str:
        text = " ".join(prompt.split())
        return f"[mock] {text[:120]}"


def get_llm_provider() -> LLMProvider:
    if settings.PROVIDER_MODE == "mock" or settings.LLM_PROVIDER == "mock":
        return MockLLMProvider()
    raise ProviderUnavailable("真实 LLM Provider 尚未配置", provider="llm")
