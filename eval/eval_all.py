"""Compute simple Gate and policy metrics from prediction JSONL."""

from __future__ import annotations

import argparse
import json
from collections import Counter
from pathlib import Path


def load_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            line = line.strip()
            if line:
                rows.append(json.loads(line))
    return rows


def accuracy(rows: list[dict], field: str, pred_field: str | None = None) -> float:
    if not rows:
        return 0.0
    key = pred_field or field
    hits = sum(1 for row in rows if row["pred"].get(key) == row["gold"].get(field))
    return hits / len(rows)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pred", default="eval/results/gate_predictions.jsonl")
    parser.add_argument("--out", default="eval/results/metrics.json")
    args = parser.parse_args()

    rows = load_jsonl(Path(args.pred))
    policy_field = (
        "policy_intervention_level"
        if rows and "policy_intervention_level" in rows[0]["pred"]
        else "intervention_level"
    )
    metrics = {
        "n": len(rows),
        "task_intent_accuracy": accuracy(rows, "task_intent"),
        "learning_context_accuracy": accuracy(rows, "learning_context"),
        "knowledge_state_accuracy": accuracy(rows, "knowledge_state"),
        "explicit_student_status_accuracy": accuracy(rows, "explicit_student_status"),
        "gate_intervention_accuracy": accuracy(rows, "intervention_level"),
        "intervention_accuracy": accuracy(rows, "intervention_level", policy_field),
        "should_guide_accuracy": accuracy(
            rows,
            "should_guide",
            "policy_should_guide" if rows and "policy_should_guide" in rows[0]["pred"] else "should_guide",
        ),
        "pred_levels": dict(Counter(row["pred"].get(policy_field) for row in rows)),
    }
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(metrics, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
