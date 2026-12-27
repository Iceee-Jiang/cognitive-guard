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
    if decision.task_intent == "verification":
        if (decision.knowledge_state == "confused" and decision.is_learning_mode) or level == "L3":
            level = "L3"
        elif level == "L0":
            level = "L1"
        reason_prefix = "User is checking their own approach or answer; intervention stays at L1 or above. "
        if level == "L2":
            reason_prefix = "User is confirming an approach or restated understanding; keep stepwise confirmation. "
        elif level == "L3":
            reason_prefix = "User submitted work that still needs correction; use diagnostic guidance. "
    elif decision.task_intent == "debugging" and decision.is_learning_mode and decision.intervention_level != "L0":
        level = decision.intervention_level
        reason_prefix = "Homework or course debugging stays guided instead of being released. "
    elif decision.task_intent in {"debugging", "creation", "information"}:
        level = "L0"
        reason_prefix = ""
    elif decision.knowledge_state == "confused" and decision.is_learning_mode:
        level = "L3"
        reason_prefix = ""
    else:
        reason_prefix = ""

    should_guide = level != "L0"
    badge_label, badge_tone = BADGES[level]
    reason = (reason_prefix + (decision.rationale or f"Policy selected {level} from the Gate decision.")).strip()
    return PolicyResult(
        intervention_level=level,  # type: ignore[arg-type]
        should_guide=should_guide,
        policy_reason=reason,
        override_allowed=True,
        override_applied=False,
        badge_label=badge_label,
        badge_tone=badge_tone,  # type: ignore[arg-type]
    )
