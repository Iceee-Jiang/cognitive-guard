"""OpenAI-compatible client for OpenDev / NextRouter Credits."""

from __future__ import annotations

import json
import time
from typing import Any

import httpx

from backend.config import Settings
from backend.multimodal import message_to_markdown

RETRYABLE_STATUS = {429, 500, 502, 503, 504}
MAX_ATTEMPTS = 3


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
        messages: list[dict[str, Any]],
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

        data = self._post("/chat/completions", payload)
        try:
            message = data["choices"][0]["message"]
            text = message_to_markdown(message)
            if text:
                return text
            return message.get("content") or ""
        except (KeyError, IndexError, TypeError) as exc:
            raise ModelClientError(f"Unexpected model response: {json.dumps(data)[:500]}") from exc

    def generate_image(self, prompt: str, model: str | None = None) -> str:
        if not self.available:
            raise ModelClientError("API key is missing or mock mode is enabled.")
        payload = {
            "model": model or self.settings.image_model,
            "prompt": prompt,
            "n": 1,
        }
        data = self._post("/images/generations", payload)
        try:
            item = data["data"][0]
        except (KeyError, IndexError, TypeError) as exc:
            raise ModelClientError(f"Unexpected image response: {json.dumps(data)[:500]}") from exc
        if item.get("url"):
            return f"![generated image]({item['url']})"
        if item.get("b64_json"):
            return f"![generated image](data:image/png;base64,{item['b64_json']})"
        raise ModelClientError("Image generation returned no image data.")

    def _post(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        headers = {
            "Authorization": f"Bearer {self.settings.api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.settings.base_url}{path}"
        last_error: Exception | None = None
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                with httpx.Client(timeout=self.settings.timeout) as client:
                    response = client.post(url, headers=headers, json=payload)
                    response.raise_for_status()
                    data = response.json()
                if not isinstance(data, dict):
                    raise ModelClientError("Unexpected model response.")
                return data
            except ModelClientError:
                raise
            except httpx.HTTPError as exc:
                last_error = exc
                if attempt >= MAX_ATTEMPTS or not _is_retryable(exc):
                    raise ModelClientError(f"Model request failed: {exc}") from exc
                time.sleep(0.6 * attempt)
        raise ModelClientError(f"Model request failed: {last_error}")


def _is_retryable(exc: httpx.HTTPError) -> bool:
    if isinstance(exc, httpx.TimeoutException):
        return False
    if isinstance(exc, httpx.HTTPStatusError):
        return exc.response.status_code in RETRYABLE_STATUS
    return isinstance(exc, httpx.TransportError)
