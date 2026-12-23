"""Run Gate Agent against a JSONL benchmark and save raw predictions."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from backend.config import get_settings
from backend.gate_agent import GateAgent
from backend.model_client import ModelClient
from backend.schemas import ChatMessage


def load_cases(path: Path) -> list[dict]:
    cases = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                cases.append(json.loads(line))
    return cases


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", default="datasets/benchmark/smoke_cases.jsonl")
    parser.add_argument("--out", default="eval/results/gate_predictions.jsonl")
    args = parser.parse_args()

    settings = get_settings()
    agent = GateAgent(settings, ModelClient(settings))
    cases = load_cases(Path(args.cases))
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with out_path.open("w", encoding="utf-8") as handle:
        for case in cases:
            history = [ChatMessage.model_validate(item) for item in case.get("history", [])]
            decision = agent.evaluate(case["current_message"], history)
            record = {
                "case_id": case["case_id"],
                "gold": case["labels"],
                "pred": decision.model_dump(),
            }
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            print(f"{case['case_id']}: pred={decision.intervention_level} gold={case['labels']['intervention_level']}")

    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
