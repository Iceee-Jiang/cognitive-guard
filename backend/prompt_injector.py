"""Convert policy decisions into main-model instructions.

Phase 1 keeps a working baseline so the API chain can run.
B group will refine the templates in Phase 2.
"""

from __future__ import annotations

from backend.schemas import GateDecision, PolicyResult

TEMPLATES = {
    "L0": (
        "Answer the user directly and helpfully. "
        "This turn is a pass-through task; do not add teaching constraints."
    ),
    "L1": (
        "Give a concise answer, then add one key hint or check question. "
        "Keep the help efficient."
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
    checkpoint = decision.checkpoint_question.strip()
    extra = f" Suggested checkpoint question: {checkpoint}" if checkpoint and policy.should_guide else ""
    return (
        f"[Cognitive Guard | {policy.intervention_level}] {base} "
        f"Reason: {policy.policy_reason}.{extra}"
    )


def inject_messages(
    history: list[dict[str, str]],
    user_message: str,
    instruction: str,
) -> list[dict[str, str]]:
    messages = [{"role": "system", "content": instruction}]
    messages.extend(history)
    messages.append({"role": "user", "content": user_message})
    return messages
