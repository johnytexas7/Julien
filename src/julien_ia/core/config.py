"""Runtime configuration."""

from __future__ import annotations

import os
from pathlib import Path

from pydantic import BaseModel, Field


def _load_dotenv(path: Path = Path(".env")) -> dict[str, str]:
    if not path.exists():
        return {}
    values: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        values[key.strip()] = value.strip().strip('"').strip("'")
    return values


class JulienSettings(BaseModel):
    """Configuration resolved from explicit values or environment variables."""

    provider: str = Field(default="mock")
    api_key: str | None = Field(default=None)
    model: str | None = Field(default=None)
    temperature: float = Field(default=0.2, ge=0.0, le=2.0)
    max_tokens: int | None = Field(default=6000)
    web_search_enabled: bool = Field(default=False)
    keep_session_files: bool = Field(default=False)
    max_zip_members: int = Field(default=200)
    max_file_size_mb: int = Field(default=50)
    work_dir: Path | None = Field(default=None)

    @classmethod
    def from_env(cls) -> "JulienSettings":
        dotenv = _load_dotenv()

        def env(name: str, default: str | None = None) -> str | None:
            return os.getenv(name) or dotenv.get(name) or default

        return cls(
            provider=env("JULIEN_IA_PROVIDER", "mock") or "mock",
            api_key=env("JULIEN_IA_API_KEY"),
            model=env("JULIEN_IA_MODEL"),
            temperature=float(env("JULIEN_IA_TEMPERATURE", "0.2") or "0.2"),
            max_tokens=int(env("JULIEN_IA_MAX_TOKENS", "6000") or "6000"),
            web_search_enabled=(env("JULIEN_IA_WEB_SEARCH_ENABLED", "false") or "false").lower()
            in {"1", "true", "yes"},
            keep_session_files=(env("JULIEN_IA_KEEP_SESSION_FILES", "false") or "false").lower()
            in {"1", "true", "yes"},
            work_dir=Path(env("JULIEN_IA_WORK_DIR") or "")
            if env("JULIEN_IA_WORK_DIR")
            else None,
        )
