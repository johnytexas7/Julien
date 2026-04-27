"""Controlled web-search boundary for future enrichment."""

from __future__ import annotations

from pydantic import BaseModel, Field


class WebSearchSource(BaseModel):
    title: str
    url: str
    summary: str
    confidence: float = Field(ge=0.0, le=1.0)


class WebSearchResult(BaseModel):
    query: str
    sources: list[WebSearchSource] = Field(default_factory=list)
    integrated_elements: list[str] = Field(default_factory=list)
    confidence: float = Field(default=0.0, ge=0.0, le=1.0)
    warning: str | None = None


class ControlledWebSearchService:
    """Interface boundary; intentionally no default network dependency."""

    def search(self, query: str, reason: str) -> WebSearchResult:
        return WebSearchResult(
            query=query,
            warning=(
                "Recherche web non configuree. Raison demandee: "
                f"{reason}. Aucun element externe integre."
            ),
            confidence=0.0,
        )
