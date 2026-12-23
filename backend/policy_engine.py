"""Map Gate decisions to L0-L3 intervention policy."""

from __future__ import annotations

from backend.schemas import GateDecision, PolicyResult

BADGES = {
    "L0": ("效率放行", "pass"),
    "L1": ("轻提示", "hint"),
    "L2": ("分步引导", "guide"),
    "L3": ("苏格拉底引导", "socratic"),
}


def apply_policy(decision: GateDecision, override: bool = False) -> PolicyResult:
    if override:
        return PolicyResult(
            intervention_level="L0",
            should_guide=False,
            policy_reason="User requested emergency override; guidance is released for this turn.",
            override_allowed=True,
            override_applied=True,
            badge_label="紧急放行",
            badge_tone="pass",
        )

    level = decision.intervention_level
    if decision.task_intent in {"debugging", "creation", "information"} and not decision.is_learning_mode:
        level = "L0"
    elif decision.knowledge_state == "confused" and decision.is_learning_mode:
        level = "L3"
    elif decision.knowledge_state == "mastered" and decision.task_intent == "verification":
        level = "L1"

    should_guide = level != "L0"
    badge_label, badge_tone = BADGES[level]
    reason = decision.rationale or f"Policy selected {level} from the Gate decision."
    return PolicyResult(
        intervention_level=level,  # type: ignore[arg-type]
        should_guide=should_guide,
        policy_reason=reason,
        override_allowed=True,
        override_applied=False,
        badge_label=badge_label,
        badge_tone=badge_tone,  # type: ignore[arg-type]
    )
