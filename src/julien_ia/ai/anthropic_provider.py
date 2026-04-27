"""Anthropic provider boundary."""

from __future__ import annotations

from julien_ia.ai.base import AIProvider, AIRequest, AIResponse
from julien_ia.core.config import JulienSettings
from julien_ia.core.exceptions import AIProviderError, MissingApiKeyError


class AnthropicProvider(AIProvider):
    name = "anthropic"

    def __init__(self, settings: JulienSettings) -> None:
        if not settings.api_key:
            raise MissingApiKeyError("Anthropic provider requires JULIEN_IA_API_KEY.")
        self.model = settings.model

    def complete(self, request: AIRequest) -> AIResponse:
        raise AIProviderError(
            "Anthropic provider is declared but not implemented yet. "
            "Use provider='mock' or provider='openai' for this version."
        )
