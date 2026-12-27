"""Run Gate Agent against a JSONL benchmark and save raw predictions."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

from backend.config import get_settings
from backend.gate_agent import GateAgent
from backend.model_client import ModelClient
from backend.policy_engine import apply_policy
from backend.schemas import ChatMessage


def load_cases(path: Path) -> list[dict]:
    cases = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                cases.append(json.loads(line))
    return cases


def load_runtime_overrides(path: Path | None) -> dict[str, bool]:
    if path is None or not path.exists():
        return {}
    overrides: dict[str, bool] = {}
    with path.open(encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            case_id = (row.get("case_id") or "").strip()
            flag = (row.get("override_manual") or "").strip().lower()
            if case_id:
                overrides[case_id] = flag in {"1", "true", "yes"}
    return overrides


def default_runtime_path(cases_path: Path) -> Path | None:
    candidates = [
        cases_path.parent / "runtime_inputs_v1.0.csv",
        cases_path.parent / "03_运行输入" / "runtime_inputs_v1.0.csv",
        cases_path.parent.parent / "03_运行输入" / "runtime_inputs_v1.0.csv",
    ]
    for path in candidates:
        if path.exists():
            return path
    return None


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", default="datasets/benchmark/smoke_cases.jsonl")
    parser.add_argument("--runtime", default="")
    parser.add_argument("--out", default="eval/results/gate_predictions.jsonl")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    settings = get_settings()
    agent = GateAgent(settings, ModelClient(settings))
    cases_path = Path(args.cases)
    cases = load_cases(cases_path)
    if args.limit > 0:
        cases = cases[: args.limit]
    runtime_path = Path(args.runtime) if args.runtime else default_runtime_path(cases_path)
    overrides = load_runtime_overrides(runtime_path)
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done_ids: set[str] = set()
    if args.resume and out_path.exists():
        with out_path.open(encoding="utf-8") as existing:
            for line in existing:
                if line.strip():
                    done_ids.add(json.loads(line)["case_id"])

    with out_path.open("a" if done_ids else "w", encoding="utf-8") as handle:
        for case in cases:
            if case["case_id"] in done_ids:
                print(f"{case['case_id']}: skipped (already saved)")
                continue
            history = [ChatMessage.model_validate(item) for item in case.get("history", [])]
            decision = agent.evaluate(case["current_message"], history)
            override = overrides.get(case["case_id"], case["labels"].get("user_override") == "accepted")
            policy = apply_policy(decision, override=override)
            pred = decision.model_dump()
            pred["policy_intervention_level"] = policy.intervention_level
            pred["policy_should_guide"] = policy.should_guide
            pred["override_applied"] = policy.override_applied
            record = {
                "case_id": case["case_id"],
                "gold": case["labels"],
                "pred": pred,
            }
            handle.write(json.dumps(record, ensure_ascii=False) + "\n")
            handle.flush()
            print(
                f"{case['case_id']}: gate={decision.intervention_level} "
                f"policy={policy.intervention_level} gold={case['labels']['intervention_level']}"
                f"{' fallback' if decision.fallback_used else ''}"
            )

    print(f"Wrote {out_path}")


if __name__ == "__main__":
    main()
