"""Google Gemini provider boundary."""

from __future__ import annotations

from julien_ia.ai.base import AIProvider, AIRequest, AIResponse
from julien_ia.core.config import JulienSettings
from julien_ia.core.exceptions import AIProviderError, MissingApiKeyError


class GeminiProvider(AIProvider):
    name = "gemini"

    def __init__(self, settings: JulienSettings) -> None:
        if not settings.api_key:
            raise MissingApiKeyError("Gemini provider requires JULIEN_IA_API_KEY.")
        self.model = settings.model

    def complete(self, request: AIRequest) -> AIResponse:
        raise AIProviderError(
            "Gemini provider is declared but not implemented yet. "
            "Use provider='mock' or provider='openai' for this version."
        )
