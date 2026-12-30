"""Check that injector templates stay distinct by intent."""

import unittest

from backend.prompt_injector import build_instruction
from backend.schemas import GateDecision, PolicyResult


def _decision(intent: str, level: str) -> GateDecision:
    return GateDecision(
        explicit_student_status="unknown",
        student_probability=0.2,
        learning_context="absent" if intent in {"information", "debugging", "creation", "other"} else "inferred",
        task_intent=intent,  # type: ignore[arg-type]
        knowledge_state="unknown",
        is_learning_mode=intent in {"learning", "verification"},
        mastery_level=0.3,
        intervention_level=level,  # type: ignore[arg-type]
        should_guide=level != "L0",
        checkpoint_question="",
        rationale="test",
        confidence=0.5,
        evidence=["test"],
    )


def _policy(level: str) -> PolicyResult:
    return PolicyResult(
        intervention_level=level,  # type: ignore[arg-type]
        should_guide=level != "L0",
        policy_reason="test",
        override_allowed=True,
        override_applied=False,
        badge_label="test",
        badge_tone="pass" if level == "L0" else "hint",
    )


class PromptInjectorIntentTests(unittest.TestCase):
    def test_l0_intents_use_different_instructions(self) -> None:
        texts = {
            intent: build_instruction(_decision(intent, "L0"), _policy("L0"))
            for intent in ("information", "debugging", "creation", "other")
        }
        self.assertIn("信息查询", texts["information"])
        self.assertIn("排错", texts["debugging"])
        self.assertIn("写作", texts["creation"])
        self.assertIn("收尾", texts["other"])
        self.assertEqual(len(set(texts.values())), 4)

    def test_verification_l3_says_wrong_first(self) -> None:
        text = build_instruction(_decision("verification", "L3"), _policy("L3"))
        self.assertIn("先明确告诉用户", text)
        self.assertIn("First clearly say", text)

    def test_learning_and_verification_l1_differ(self) -> None:
        learning = build_instruction(_decision("learning", "L1"), _policy("L1"))
        verification = build_instruction(_decision("verification", "L1"), _policy("L1"))
        self.assertIn("定义", learning)
        self.assertIn("核对", verification)
        self.assertNotEqual(learning, verification)

    def test_l2_asks_for_a_complete_subgoal(self) -> None:
        text = build_instruction(_decision("learning", "L2"), _policy("L2"))
        self.assertIn("完整小目标", text)
        self.assertIn("先请用户整理方程", text)
        self.assertIn("不要再问移项后等于什么", text)
        self.assertIn("直接请他求未知量", text)


if __name__ == "__main__":
    unittest.main()
