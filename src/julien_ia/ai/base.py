"""AI provider abstractions."""

from __future__ import annotations

from abc import ABC, abstractmethod

from pydantic import BaseModel, Field


class AIMessage(BaseModel):
    role: str
    content: str


class AIRequest(BaseModel):
    system_prompt: str
    user_prompt: str
    response_format: str = "json"
    temperature: float = 0.2
    max_tokens: int | None = None


class AIResponse(BaseModel):
    content: str
    provider: str
    model: str | None = None
    raw: dict | None = None
    warnings: list[str] = Field(default_factory=list)


class AIProvider(ABC):
    name: str

    @abstractmethod
    def complete(self, request: AIRequest) -> AIResponse:
        """Return a completion from the configured AI provider."""
