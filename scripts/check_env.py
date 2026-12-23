"""Check local runtime before a demo."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.config import get_settings  # noqa: E402


def main() -> None:
    settings = get_settings()
    print(f"Python: {sys.version.split()[0]}")
    print(f"Mock mode: {settings.mock_mode}")
    print(f"API key configured: {bool(settings.api_key)}")
    print(f"Base URL: {settings.base_url}")
    print(f"Frontend exists: {(settings.frontend_dir / 'index.html').exists()}")
    print(f"Gate schema exists: {(settings.schema_dir / 'gate_decision_schema.json').exists()}")


if __name__ == "__main__":
    main()
