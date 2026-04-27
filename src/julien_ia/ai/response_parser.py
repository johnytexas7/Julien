"""Robust JSON parser for AI responses."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class ParsedAIResponse:
    payload: dict[str, Any] | None
    raw_response: str
    error: str | None = None

    @property
    def ok(self) -> bool:
        return self.payload is not None and self.error is None


class AIResponseParser:
    def parse(self, content: str) -> ParsedAIResponse:
        try:
            payload = json.loads(content)
            if isinstance(payload, dict):
                return ParsedAIResponse(payload=payload, raw_response=content)
            return ParsedAIResponse(
                payload=None,
                raw_response=content,
                error="AI JSON response is not an object.",
            )
        except json.JSONDecodeError:
            pass

        extracted = self._extract_first_json_object(content)
        if extracted is None:
            return ParsedAIResponse(
                payload=None,
                raw_response=content,
                error="AI response did not contain a valid JSON object.",
            )
        try:
            payload = json.loads(extracted)
        except json.JSONDecodeError as exc:
            return ParsedAIResponse(
                payload=None,
                raw_response=content,
                error=f"Extracted JSON is invalid: {exc}",
            )
        if not isinstance(payload, dict):
            return ParsedAIResponse(
                payload=None,
                raw_response=content,
                error="Extracted JSON is not an object.",
            )
        return ParsedAIResponse(payload=payload, raw_response=content)

    def save_raw(self, parsed: ParsedAIResponse, output_path: Path) -> Path:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        output_path.write_text(parsed.raw_response, encoding="utf-8")
        return output_path

    def _extract_first_json_object(self, content: str) -> str | None:
        start = content.find("{")
        if start == -1:
            return None
        depth = 0
        in_string = False
        escape = False
        for index, char in enumerate(content[start:], start=start):
            if in_string:
                if escape:
                    escape = False
                elif char == "\\":
                    escape = True
                elif char == '"':
                    in_string = False
                continue
            if char == '"':
                in_string = True
            elif char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
                if depth == 0:
                    return content[start : index + 1]
        return None
