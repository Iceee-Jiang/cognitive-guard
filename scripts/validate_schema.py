"""Validate smoke, demo, temporary, and optional v1.0 JSONL files against the benchmark schema."""

from __future__ import annotations

import json
from pathlib import Path

from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parent.parent
SCHEMA = json.loads((ROOT / "schemas" / "benchmark_case_schema.json").read_text(encoding="utf-8"))
VALIDATOR = Draft202012Validator(SCHEMA)
FILES = [
    ROOT / "datasets" / "benchmark" / "smoke_cases.jsonl",
    ROOT / "datasets" / "benchmark" / "demo_cases.jsonl",
    ROOT / "datasets" / "benchmark" / "temp_small.jsonl",
]
OPTIONAL_FILES = [
    ROOT / "datasets" / "benchmark" / "v1.0" / "01_数据" / "cognitive_guard_benchmark_v1.0.jsonl",
    ROOT / "datasets" / "benchmark" / "v1.0" / "07_Demo子集" / "demo_cases_v1.0.jsonl",
    ROOT / "datasets" / "benchmark" / "v1.0" / "06_建议分组" / "train.jsonl",
    ROOT / "datasets" / "benchmark" / "v1.0" / "06_建议分组" / "validation.jsonl",
    ROOT / "datasets" / "benchmark" / "v1.0" / "06_建议分组" / "test.jsonl",
]


def main() -> None:
    errors = 0
    for path in [*FILES, *[item for item in OPTIONAL_FILES if item.exists()]]:
        with path.open(encoding="utf-8") as handle:
            for index, line in enumerate(handle, start=1):
                if not line.strip():
                    continue
                case = json.loads(line)
                for error in VALIDATOR.iter_errors(case):
                    errors += 1
                    print(f"{path.name}:{index}: {error.message}")
    if errors:
        raise SystemExit(f"{errors} schema error(s)")
    checked = [path.name for path in [*FILES, *[item for item in OPTIONAL_FILES if item.exists()]]]
    print("All checked cases match benchmark_case_schema.json")
    print("Checked: " + ", ".join(checked))


if __name__ == "__main__":
    main()
