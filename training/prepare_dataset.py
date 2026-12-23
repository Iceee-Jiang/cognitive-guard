"""Prepare a later training file from reviewed Gate logs."""

from __future__ import annotations

import json
from pathlib import Path


def main() -> None:
    source = Path("data/logs/events.jsonl")
    target = Path("datasets/processed/gate_train_candidates.jsonl")
    target.parent.mkdir(parents=True, exist_ok=True)
    count = 0
    with target.open("w", encoding="utf-8") as out:
        if source.exists():
            with source.open(encoding="utf-8") as handle:
                for line in handle:
                    if not line.strip():
                        continue
                    event = json.loads(line)
                    if event.get("type") != "gate_evaluate":
                        continue
                    out.write(json.dumps(event, ensure_ascii=False) + "\n")
                    count += 1
    print(f"Wrote {count} candidate rows to {target}")


if __name__ == "__main__":
    main()
