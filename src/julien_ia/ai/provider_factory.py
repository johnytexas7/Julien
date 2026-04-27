"""AI provider factory."""

from __future__ import annotations

from julien_ia.ai.anthropic_provider import AnthropicProvider
from julien_ia.ai.gemini_provider import GeminiProvider
from julien_ia.ai.mistral_provider import MistralProvider
from julien_ia.ai.mock_provider import MockAIProvider
from julien_ia.ai.openai_provider import OpenAIProvider
from julien_ia.core.config import JulienSettings
from julien_ia.core.exceptions import AIProviderError


class AIProviderFactory:
    @staticmethod
    def create(settings: JulienSettings):
        provider = settings.provider.lower().strip()
        if provider in {"mock", "local-mock", "offline"}:
            return MockAIProvider()
        if provider == "openai":
            return OpenAIProvider(settings)
        if provider == "anthropic":
            return AnthropicProvider(settings)
        if provider in {"gemini", "google", "google-gemini"}:
            return GeminiProvider(settings)
        if provider == "mistral":
            return MistralProvider(settings)
        raise AIProviderError(f"Unsupported AI provider: {settings.provider}")
