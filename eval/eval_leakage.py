"""Phase 1 stub for answer-leakage checks.

Full leakage judging needs human or model review of main-model answers.
This script currently reports how many smoke cases expect guidance.
"""

from __future__ import annotations

import json
from pathlib import Path


def main() -> None:
    path = Path("datasets/benchmark/smoke_cases.jsonl")
    total = 0
    guided = 0
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if not line.strip():
                continue
            case = json.loads(line)
            total += 1
            if case["labels"].get("should_guide"):
                guided += 1
    print(json.dumps({"cases": total, "should_guide_cases": guided}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
