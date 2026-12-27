"""Live Gate+Policy check against the 20-case v0.5 review set."""

from __future__ import annotations

import json
from pathlib import Path

from backend.config import get_settings
from backend.gate_agent import GateAgent
from backend.model_client import ModelClient
from backend.policy_engine import apply_policy
from backend.schemas import ChatMessage

ROOT = Path(__file__).resolve().parents[1]
GOLD_PATH = ROOT / "eval" / "results" / "review20_gold.json"
OUT_PATH = ROOT / "eval" / "results" / "review20_gate.json"


def parse_history(raw: str) -> list[ChatMessage]:
    if not raw or raw.strip() in {"（无历史）", "(无历史)"}:
        return []
    messages: list[ChatMessage] = []
    role = None
    lines: list[str] = []

    def flush() -> None:
        if role and lines:
            messages.append(ChatMessage(role=role, content="\n".join(lines).strip()))

    for line in str(raw).splitlines():
        if line.startswith(("用户：", "用户:")):
            flush()
            role = "user"
            lines = [line.split("：", 1)[-1] if "：" in line else line.split(":", 1)[-1]]
        elif line.startswith(("助手：", "助手:")):
            flush()
            role = "assistant"
            lines = [line.split("：", 1)[-1] if "：" in line else line.split(":", 1)[-1]]
        else:
            lines.append(line)
    flush()
    return messages


def main() -> None:
    gold = json.loads(GOLD_PATH.read_text(encoding="utf-8"))
    settings = get_settings()
    gate = GateAgent(settings, ModelClient(settings))
    rows = []
    ok = {"level": 0, "intent": 0, "knowledge": 0, "context": 0, "student": 0}
    for case in gold:
        decision = gate.evaluate(case["current"], parse_history(case["history"]))
        policy = apply_policy(decision)
        gold_student = "unknown" if case["student"] == "maybe" else case["student"]
        row = {
            "case_id": case["case_id"],
            "type": case["type"],
            "gold_level": case["level"],
            "gold_intent": case["intent"],
            "gold_knowledge": case["knowledge"],
            "gold_context": case["context"],
            "gold_student": case["student"],
            "pred_gate_level": decision.intervention_level,
            "pred_policy_level": policy.intervention_level,
            "pred_intent": decision.task_intent,
            "pred_knowledge": decision.knowledge_state,
            "pred_context": decision.learning_context,
            "pred_student": decision.explicit_student_status,
            "pred_prob": decision.student_probability,
            "fallback": decision.fallback_used,
            "rationale": decision.rationale,
            "policy_reason": policy.policy_reason,
        }
        row["level_ok"] = row["pred_policy_level"] == row["gold_level"]
        row["intent_ok"] = row["pred_intent"] == row["gold_intent"]
        row["knowledge_ok"] = row["pred_knowledge"] == row["gold_knowledge"]
        row["context_ok"] = row["pred_context"] == row["gold_context"]
        row["student_ok"] = row["pred_student"] == gold_student
        for key, field in (
            ("level", "level_ok"),
            ("intent", "intent_ok"),
            ("knowledge", "knowledge_ok"),
            ("context", "context_ok"),
            ("student", "student_ok"),
        ):
            ok[key] += int(row[field])
        rows.append(row)
        print(
            f"{row['case_id']}: gold={row['gold_level']} pred={row['pred_policy_level']} "
            f"intent={row['pred_intent']} know={row['pred_knowledge']} "
            f"student={row['pred_student']}/{row['pred_prob']:.2f} fallback={row['fallback']}"
        )
    OUT_PATH.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
    print("SUMMARY", {key: f"{value}/20" for key, value in ok.items()})


if __name__ == "__main__":
    main()
