"""Retry transient model API disconnects."""

from __future__ import annotations

import unittest
from unittest.mock import patch

import httpx

from backend.model_client import ModelClient, ModelClientError


class DummySettings:
    api_key = "test-key"
    mock_mode = False
    timeout = 5
    base_url = "https://example.test/v1"
    image_model = "img"


class FakeResponse:
    def __init__(self, payload: dict | None = None, status_code: int = 200) -> None:
        self._payload = payload or {"choices": [{"message": {"content": "ok"}}]}
        self.status_code = status_code
        self.request = httpx.Request("POST", "https://example.test/v1/chat/completions")

    def raise_for_status(self) -> None:
        if self.status_code >= 400:
            raise httpx.HTTPStatusError(
                f"status {self.status_code}",
                request=self.request,
                response=httpx.Response(self.status_code, request=self.request),
            )

    def json(self) -> dict:
        return self._payload


class ModelClientRetryTests(unittest.TestCase):
    def test_retries_disconnect_then_succeeds(self) -> None:
        calls = {"count": 0}

        class FakeClient:
            def __init__(self, *args, **kwargs) -> None:
                pass

            def __enter__(self):
                return self

            def __exit__(self, *args) -> bool:
                return False

            def post(self, *args, **kwargs):
                calls["count"] += 1
                if calls["count"] == 1:
                    raise httpx.RemoteProtocolError("Server disconnected without sending a response.")
                return FakeResponse()

        client = ModelClient(DummySettings())  # type: ignore[arg-type]
        with patch("backend.model_client.httpx.Client", FakeClient), patch("backend.model_client.time.sleep"):
            text = client.chat([{"role": "user", "content": "hi"}], model="demo")
        self.assertEqual(text, "ok")
        self.assertEqual(calls["count"], 2)

    def test_does_not_retry_unauthorized(self) -> None:
        calls = {"count": 0}

        class FakeClient:
            def __init__(self, *args, **kwargs) -> None:
                pass

            def __enter__(self):
                return self

            def __exit__(self, *args) -> bool:
                return False

            def post(self, *args, **kwargs):
                calls["count"] += 1
                return FakeResponse(status_code=401)

        client = ModelClient(DummySettings())  # type: ignore[arg-type]
        with patch("backend.model_client.httpx.Client", FakeClient), patch("backend.model_client.time.sleep"):
            with self.assertRaises(ModelClientError):
                client.chat([{"role": "user", "content": "hi"}], model="demo")
        self.assertEqual(calls["count"], 1)


if __name__ == "__main__":
    unittest.main()
