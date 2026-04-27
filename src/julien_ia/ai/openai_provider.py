"""OpenAI provider implementation."""

from __future__ import annotations

from julien_ia.ai.base import AIProvider, AIRequest, AIResponse
from julien_ia.core.config import JulienSettings
from julien_ia.core.exceptions import AIProviderError, MissingApiKeyError


class OpenAIProvider(AIProvider):
    name = "openai"

    def __init__(self, settings: JulienSettings) -> None:
        if not settings.api_key:
            raise MissingApiKeyError("OpenAI provider requires JULIEN_IA_API_KEY.")
        self.api_key = settings.api_key
        self.model = settings.model or "gpt-4.1"

    def complete(self, request: AIRequest) -> AIResponse:
        try:
            from openai import OpenAI
        except ImportError as exc:
            raise AIProviderError(
                "The 'openai' package is required for provider='openai'. "
                "Install it with: pip install openai"
            ) from exc

        client = OpenAI(api_key=self.api_key)
        try:
            response = client.responses.create(
                model=self.model,
                input=[
                    {"role": "system", "content": request.system_prompt},
                    {"role": "user", "content": request.user_prompt},
                ],
                temperature=request.temperature,
                max_output_tokens=request.max_tokens,
                text={"format": {"type": "json_object"}},
            )
        except TypeError:
            response = client.responses.create(
                model=self.model,
                input=[
                    {"role": "system", "content": request.system_prompt},
                    {"role": "user", "content": request.user_prompt},
                ],
                temperature=request.temperature,
                max_output_tokens=request.max_tokens,
            )
        except Exception as exc:
            raise AIProviderError(f"OpenAI request failed: {exc}") from exc

        content = getattr(response, "output_text", None)
        if not content:
            content = str(response)
        return AIResponse(
            content=content,
            provider=self.name,
            model=self.model,
            raw=response.model_dump() if hasattr(response, "model_dump") else None,
        )
