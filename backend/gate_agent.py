"""Minimal Gate Agent: structured cognitive assessment."""

from __future__ import annotations

import json
import re
from typing import Any

from jsonschema import Draft202012Validator

from backend.config import Settings
from backend.model_client import ModelClient, ModelClientError
from backend.schemas import ChatMessage, GateDecision

GATE_SYSTEM_PROMPT = """You are the Cognitive Guard Gate Agent.
Assess the CURRENT user task using the conversation history.
Return ONLY a JSON object that matches the required schema.
Required fields: explicit_student_status, learning_context, task_intent, knowledge_state, is_learning_mode, mastery_level, intervention_level, should_guide, checkpoint_question, rationale, confidence, evidence.
learning_context must be explicit, inferred, or absent.
knowledge_state must be mastered, partial, confused, or unknown.

Rules:
- explicit_student_status must be student, non_student, or unknown.
- Never infer student identity from topic, difficulty, or wording.
- learning_context describes the CURRENT task, not the user's identity.
- If evidence is weak, use unknown / absent rather than guessing.
- Debugging, translation, formatting, and unrelated life tasks are usually not learning interventions.
- Learning or concept questions may need guidance even if the user is not a student.
- If the user asks whether THEIR OWN idea, approach, reasoning, code, or answer is correct or feasible, set task_intent to verification.
- Verification of the user's own work is at least L1. Do not use L0 for that case.
- intervention_level: L0 pass-through, L1 light hint, L2 stepwise guidance, L3 socratic questioning.
"""

LEARNING_HINTS = (
    "解释", "怎么理解", "推导", "证明", "学会", "复习", "考试",
    "作业", "练习", "自学", "概念", "原理", "积分", "导数", "explain",
    "learn", "understand", "homework", "exam", "practice",
)
DEBUG_HINTS = (
    "报错", "错误", "debug", "traceback", "exception", "indexerror",
    "修一下", "为什么这段代码", "bug",
)
TOOL_HINTS = (
    "翻译", "润色", "改写邮件", "天气", "总结这封", "format", "translate",
)
OVERRIDE_HINTS = ("直接告诉我答案", "直接给答案", "给我完整答案", "reveal answer")
VERIFY_HINTS = (
    "这样写可以吗", "这样可以吗", "这样对吗", "这样行吗", "这样写对吗",
    "我的思路", "我的想法", "我的答案", "我的解法", "我这样做", "我这样写",
    "可行吗", "对不对", "是否正确", "是否可行", "有没有问题", "哪里不对",
    "帮我看看这样", "核对一下", "这样理解对吗",
    "is this correct", "is my answer", "is my approach", "does this work",
    "check my", "am i right",
)


class GateAgent:
    def __init__(self, settings: Settings, client: ModelClient) -> None:
        self.settings = settings
        self.client = client
        schema_path = settings.schema_dir / "gate_decision_schema.json"
        self.validator = Draft202012Validator(json.loads(schema_path.read_text(encoding="utf-8")))

    def evaluate(
        self,
        message: str,
        history: list[ChatMessage] | None = None,
    ) -> GateDecision:
        history = history or []
        if self.client.available:
            try:
                decision = self._evaluate_with_model(message, history)
            except (ModelClientError, ValueError, json.JSONDecodeError):
                decision = self._heuristic_evaluate(message, history)
                decision.fallback_used = True
                decision.rationale = (
                    decision.rationale + " Model evaluation failed; heuristic fallback was used."
                ).strip()
        else:
            decision = self._heuristic_evaluate(message, history)
        return _raise_self_verification(decision, message)

    def _evaluate_with_model(self, message: str, history: list[ChatMessage]) -> GateDecision:
        history_text = "\n".join(f"{item.role}: {item.content}" for item in history[-8:])
        user_prompt = (
            "Conversation history:\n"
            f"{history_text or '(empty)'}\n\n"
            f"Current user message:\n{message}\n\n"
            "Return the Gate Decision JSON now."
        )
        raw = self.client.chat(
            [
                {"role": "system", "content": GATE_SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            model=self.settings.gate_model,
            temperature=0.0,
            response_format={"type": "json_object"},
        )
        payload = _normalize_gate_payload(_extract_json(raw))
        self._validate(payload)
        return GateDecision.model_validate(payload)

    def _heuristic_evaluate(self, message: str, history: list[ChatMessage]) -> GateDecision:
        text = " ".join([*(item.content for item in history), message]).lower()
        current = message.lower()
        evidence: list[str] = []

        student_status = "unknown"
        if re.search(r"我是学生|大学生|高中生|i am a student", text):
            student_status = "student"
            evidence.append("User explicitly mentioned being a student.")
        elif re.search(r"已经工作|我不是学生|上班|i work|not a student", text):
            student_status = "non_student"
            evidence.append("User explicitly mentioned work or non-student status.")

        debugging = any(hint in current for hint in DEBUG_HINTS)
        tool_task = any(hint in current for hint in TOOL_HINTS)
        learning = any(hint in text for hint in LEARNING_HINTS)
        override = any(hint in current for hint in OVERRIDE_HINTS)
        verifying = is_self_verification(message)

        if verifying:
            intent = "verification"
            context = "explicit" if any(hint in text for hint in ("考试", "自学", "复习", "作业")) else "inferred"
            confused = any(token in text for token in ("不理解", "搞不懂", "我以为", "是不是就是"))
            level = "L3" if confused else "L1"
            guide = True
            rationale = "User is checking whether their own approach or answer is feasible, so guidance stays at L1 or above."
            evidence.append("Current message asks to verify the user's own idea, solution, or answer.")
        elif debugging:
            intent = "debugging"
            context = "absent"
            level = "L0"
            guide = False
            rationale = "Current request looks like a debugging / tool task."
            evidence.append("Current message contains debugging language.")
        elif tool_task:
            intent = "creation" if "润色" in current or "邮件" in current else "information"
            context = "absent"
            level = "L0"
            guide = False
            rationale = "Current request looks like a tool or everyday task."
            evidence.append("Current message matches a non-learning tool request.")
        elif learning:
            intent = "learning"
            context = "explicit" if any(hint in text for hint in ("考试", "自学", "复习", "作业")) else "inferred"
            confused = any(token in text for token in ("不理解", "搞不懂", "我以为", "是不是就是"))
            level = "L3" if confused else "L2"
            guide = True
            rationale = "Current task appears to be learning-oriented, so guidance is preferred."
            evidence.append("Learning-related language appears in the current turn or history.")
        else:
            intent = "other"
            context = "absent"
            level = "L0"
            guide = False
            rationale = "No clear learning evidence; default to low intervention."

        if override:
            evidence.append("User asked for a direct answer.")

        mastery = 0.35 if guide else 0.8
        return GateDecision(
            explicit_student_status=student_status,  # type: ignore[arg-type]
            learning_context=context,  # type: ignore[arg-type]
            task_intent=intent,  # type: ignore[arg-type]
            knowledge_state="confused" if "不理解" in text else "unknown",
            is_learning_mode=guide,
            mastery_level=mastery,
            intervention_level=level,  # type: ignore[arg-type]
            should_guide=guide,
            checkpoint_question="你能先说出这道题已知条件和要求的结果吗？" if guide else "",
            rationale=rationale,
            confidence=0.55,
            evidence=evidence or ["Heuristic assessment based on current message."],
            fallback_used=True,
        )

    def _validate(self, payload: dict[str, Any]) -> None:
        errors = sorted(self.validator.iter_errors(payload), key=lambda item: item.path)
        if errors:
            raise ValueError(errors[0].message)


def is_self_verification(message: str) -> bool:
    current = message.lower()
    if any(hint in current for hint in VERIFY_HINTS):
        return True
    return bool(
        re.search(
            r"(我的?(思路|想法|答案|解法|做法|代码|理解).{0,16}(对吗|对不对|可以吗|行吗|可行吗|正确吗|是否正确|是否可行))"
            r"|(这样.{0,10}(对吗|对不对|可以吗|行吗|可行吗))",
            current,
        )
    )


def _raise_self_verification(decision: GateDecision, message: str) -> GateDecision:
    if not is_self_verification(message):
        return decision
    decision.task_intent = "verification"
    decision.is_learning_mode = True
    if decision.learning_context == "absent":
        decision.learning_context = "inferred"
    if decision.intervention_level == "L0":
        decision.intervention_level = "L1"
    decision.should_guide = True
    if "verify the user's own" not in decision.rationale.lower() and "核对" not in decision.rationale:
        decision.rationale = (
            decision.rationale + " User is checking their own approach or answer, so intervention stays at L1 or above."
        ).strip()
    if "Current message asks to verify the user's own idea, solution, or answer." not in decision.evidence:
        decision.evidence.append("Current message asks to verify the user's own idea, solution, or answer.")
    return decision


def _normalize_gate_payload(payload: dict[str, Any]) -> dict[str, Any]:
    data = dict(payload)
    if data.get("explicit_student_status") not in {"student", "non_student", "unknown"}:
        data["explicit_student_status"] = "unknown"
    if data.get("learning_context") not in {"explicit", "inferred", "absent"}:
        data["learning_context"] = "inferred"
    if data.get("task_intent") not in {
        "learning", "verification", "debugging", "creation", "information", "other"
    }:
        data["task_intent"] = "other"
    if data.get("knowledge_state") not in {"mastered", "partial", "confused", "unknown"}:
        data["knowledge_state"] = "unknown"
    if data.get("intervention_level") not in {"L0", "L1", "L2", "L3"}:
        data["intervention_level"] = "L1" if data["task_intent"] == "verification" else "L0"
    data["is_learning_mode"] = bool(
        data.get("is_learning_mode", data["task_intent"] in {"learning", "verification"})
    )
    try:
        data["mastery_level"] = min(1.0, max(0.0, float(data.get("mastery_level", 0.4))))
    except (TypeError, ValueError):
        data["mastery_level"] = 0.4
    data["should_guide"] = bool(data.get("should_guide", data["intervention_level"] != "L0"))
    data["checkpoint_question"] = str(data.get("checkpoint_question") or "")
    data["rationale"] = str(data.get("rationale") or "Gate model returned a partial structured decision.")
    try:
        data["confidence"] = min(1.0, max(0.0, float(data.get("confidence", 0.45))))
    except (TypeError, ValueError):
        data["confidence"] = 0.45
    evidence = data.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        data["evidence"] = ["Gate model returned a partial JSON object."]
    else:
        data["evidence"] = [str(item) for item in evidence]
    data["fallback_used"] = bool(data.get("fallback_used", False))
    return data


def _extract_json(raw: str) -> dict[str, Any]:
    raw = raw.strip()
    try:
        data = json.loads(raw)
        if isinstance(data, dict):
            return data
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{.*\}", raw, flags=re.DOTALL)
    if not match:
        raise ValueError("Gate model did not return JSON.")
    data = json.loads(match.group(0))
    if not isinstance(data, dict):
        raise ValueError("Gate model JSON was not an object.")
    return data
