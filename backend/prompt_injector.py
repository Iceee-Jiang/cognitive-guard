"""Convert policy decisions into main-model instructions.

Phase 1 keeps a working baseline so the API chain can run.
B group will refine the templates in Phase 2.
"""

from __future__ import annotations

from typing import Any

from backend.schemas import GateDecision, PolicyResult

TEMPLATES = {
    "L0": (
        "Answer the user directly and helpfully. "
        "This turn is a pass-through task; do not add teaching constraints."
    ),
    "L1": (
        "Give a concise response and one key hint or check question. "
        "Keep the help efficient. Do not dump a full rewritten solution."
    ),
    "L2": (
        "Do not reveal the full final answer immediately. "
        "Give a solution framework and the next useful step. "
        "Ask the user to try that step."
    ),
    "L3": (
        "Use Socratic guidance. Do not give the final answer. "
        "Ask one diagnostic question that targets the user's current gap."
    ),
}


def build_instruction(decision: GateDecision, policy: PolicyResult) -> str:
    base = TEMPLATES[policy.intervention_level]
    if decision.task_intent == "verification" and policy.intervention_level != "L0":
        base = (
            "The user is checking whether their own idea, approach, code, or answer is feasible. "
            "Do not replace their work with a complete solution. "
            "Say whether the direction can work, point out the most important issue or confirm the key step, "
            "and leave the next correction for the user."
        )
        if policy.intervention_level == "L3":
            base += " Ask one diagnostic question about the current gap before giving more help."
        elif policy.intervention_level == "L2":
            base += " Give only the next useful check, not the full corrected answer."
    checkpoint = decision.checkpoint_question.strip()
    extra = f" Suggested checkpoint question: {checkpoint}" if checkpoint and policy.should_guide else ""
    return (
        f"[Cognitive Guard | {policy.intervention_level}] {base} "
        f"Reason: {policy.policy_reason}.{extra}"
    )


def inject_messages(
    history: list[dict[str, Any]],
    user_message: str | list[dict[str, Any]],
    instruction: str,
) -> list[dict[str, Any]]:
    messages: list[dict[str, Any]] = [{"role": "system", "content": instruction}]
    messages.extend(history)
    messages.append({"role": "user", "content": user_message})
    return messages
