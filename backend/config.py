"""Runtime configuration loaded from environment variables."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
load_dotenv(ROOT_DIR / ".env")


def _first_env(*names: str, default: str = "") -> str:
    for name in names:
        value = os.getenv(name)
        if value:
            return value.strip()
    return default


@lru_cache(maxsize=1)
def get_settings() -> "Settings":
    return Settings()


class Settings:
    def __init__(self) -> None:
        self.root_dir = ROOT_DIR
        self.api_key = _first_env("OPENDEV_API_KEY", "OPENAI_API_KEY")
        self.base_url = _first_env(
            "OPENDEV_BASE_URL",
            "OPENAI_BASE_URL",
            default="https://api.openai-next.com/v1",
        ).rstrip("/")
        self.gate_model = _first_env("GATE_MODEL", default="gpt-4o-mini")
        self.main_model = _first_env("MAIN_MODEL", default="gpt-4o-mini")
        self.image_model = _first_env("IMAGE_MODEL", default="gpt-image-2")
        self.host = _first_env("APP_HOST", default="127.0.0.1")
        self.port = int(_first_env("APP_PORT", default="8000"))
        self.timeout = float(_first_env("REQUEST_TIMEOUT_SECONDS", default="45"))
        mock_mode = _first_env("MOCK_MODE", default="auto").lower()
        if mock_mode in {"1", "true", "yes", "on"}:
            self.mock_mode = True
        elif mock_mode in {"0", "false", "no", "off"}:
            self.mock_mode = False
        else:
            self.mock_mode = not bool(self.api_key)

        self.state_dir = ROOT_DIR / "data" / "state"
        self.log_dir = ROOT_DIR / "data" / "logs"
        self.schema_dir = ROOT_DIR / "schemas"
        self.frontend_dir = ROOT_DIR / "frontend" / "demo-web"
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.log_dir.mkdir(parents=True, exist_ok=True)
