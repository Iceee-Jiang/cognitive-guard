"""OpenAI-compatible client for OpenDev / NextRouter Credits."""

from __future__ import annotations

import json
from typing import Any

import httpx

from backend.config import Settings


class ModelClientError(RuntimeError):
    pass


class ModelClient:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def available(self) -> bool:
        return bool(self.settings.api_key) and not self.settings.mock_mode

    def chat(
        self,
        messages: list[dict[str, str]],
        model: str,
        *,
        temperature: float = 0.3,
        response_format: dict[str, Any] | None = None,
    ) -> str:
        if not self.available:
            raise ModelClientError("API key is missing or mock mode is enabled.")

        payload: dict[str, Any] = {
            "model": model,
            "messages": messages,
            "temperature": temperature,
        }
        if response_format:
            payload["response_format"] = response_format

        headers = {
            "Authorization": f"Bearer {self.settings.api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.settings.base_url}/chat/completions"
        try:
            with httpx.Client(timeout=self.settings.timeout) as client:
                response = client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                data = response.json()
        except httpx.HTTPError as exc:
            raise ModelClientError(f"Model request failed: {exc}") from exc

        try:
            return data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as exc:
            raise ModelClientError(f"Unexpected model response: {json.dumps(data)[:500]}") from exc
