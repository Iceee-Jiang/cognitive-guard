"""Append-only structured logs with simple redaction."""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from backend.config import Settings

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
KEY_RE = re.compile(r"(sk-|rk-|ghp_)[A-Za-z0-9_\-]+")


def redact(text: str) -> str:
    text = EMAIL_RE.sub("[redacted-email]", text)
    return KEY_RE.sub("[redacted-secret]", text)


class EventLogger:
    def __init__(self, settings: Settings) -> None:
        self.path: Path = settings.log_dir / "events.jsonl"

    def write(self, event: dict[str, Any]) -> None:
        safe = json.loads(redact(json.dumps(event, ensure_ascii=False)))
        safe["ts"] = datetime.now(timezone.utc).isoformat()
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(safe, ensure_ascii=False) + "\n")
