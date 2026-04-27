"""Mistral provider boundary."""

from __future__ import annotations

from julien_ia.ai.base import AIProvider, AIRequest, AIResponse
from julien_ia.core.config import JulienSettings
from julien_ia.core.exceptions import AIProviderError, MissingApiKeyError


class MistralProvider(AIProvider):
    name = "mistral"

    def __init__(self, settings: JulienSettings) -> None:
        if not settings.api_key:
            raise MissingApiKeyError("Mistral provider requires JULIEN_IA_API_KEY.")
        self.model = settings.model

    def complete(self, request: AIRequest) -> AIResponse:
        raise AIProviderError(
            "Mistral provider is declared but not implemented yet. "
            "Use provider='mock' or provider='openai' for this version."
        )
