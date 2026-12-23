"""Lightweight local session state. Phase 1 stores only the latest turn summary."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from backend.config import Settings


class StateStore:
    def __init__(self, settings: Settings) -> None:
        self.path = settings.state_dir / "sessions.json"
        if not self.path.exists():
            self.path.write_text("{}", encoding="utf-8")

    def load(self, session_id: str) -> dict[str, Any]:
        data = json.loads(self.path.read_text(encoding="utf-8") or "{}")
        return data.get(session_id, {"turns": 0, "last_level": None})

    def update(self, session_id: str, payload: dict[str, Any]) -> dict[str, Any]:
        data = json.loads(self.path.read_text(encoding="utf-8") or "{}")
        current = data.get(session_id, {"turns": 0})
        current.update(payload)
        current["turns"] = int(current.get("turns", 0)) + 1
        data[session_id] = current
        self.path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        return current
