"""Knowledge trace parsing and mock fallback."""

import unittest

from backend.knowledge_trace import build_knowledge_trace, parse_trace_nodes
from backend.schemas import GateDecision


class DummySettings:
    mock_mode = True
    gate_model = "gpt-4o-mini"


class LiveSettings:
    mock_mode = False
    gate_model = "gpt-4o-mini"


class DummyClient:
    available = False


class FakeTraceClient:
    available = True

    def chat(self, *args, **kwargs) -> str:
        return '{"nodes":[{"label":"零向量","status":"mastered","evidence":"已经解释定义"}]}'


class KnowledgeTraceTests(unittest.TestCase):
    def test_parse_keeps_order_and_status(self) -> None:
        nodes = parse_trace_nodes(
            '{"nodes":['
            '{"label":"零向量","status":"mastered","evidence":"求出 -2"},'
            '{"label":"加法逆元","status":"needs_support","evidence":"还在整理方程"},'
            '{"label":"零向量","status":"mastered"}'
            "]}"
        )
        self.assertEqual([item["label"] for item in nodes], ["零向量", "加法逆元"])
        self.assertEqual(nodes[0]["status"], "mastered")
        self.assertEqual(nodes[1]["status"], "needs_support")

    def test_unknown_status_becomes_needs_support(self) -> None:
        nodes = parse_trace_nodes('{"nodes":[{"label":"数乘定义","status":"partial"}]}')
        self.assertEqual(nodes[0]["status"], "needs_support")

    def test_gate_decision_still_builds(self) -> None:
        decision = GateDecision(task_intent="learning", is_learning_mode=True)
        self.assertTrue(decision.is_learning_mode)

    def test_closing_turn_keeps_prior_learning_topic(self) -> None:
        decision = GateDecision(task_intent="other", is_learning_mode=False, knowledge_state="unknown")
        nodes = build_knowledge_trace(
            LiveSettings(),  # type: ignore[arg-type]
            FakeTraceClient(),  # type: ignore[arg-type]
            [
                {"role": "user", "content": "什么是向量空间的零向量？"},
                {"role": "assistant", "content": "零向量加上任何向量都不变。"},
            ],
            "好的，我明白了，谢谢",
            "不客气。",
            decision,
        )
        self.assertEqual(nodes[0]["label"], "零向量")
        self.assertEqual(nodes[0]["status"], "mastered")

    def test_first_closing_turn_without_history_stays_empty(self) -> None:
        decision = GateDecision(task_intent="other", is_learning_mode=False)
        nodes = build_knowledge_trace(
            DummySettings(),  # type: ignore[arg-type]
            DummyClient(),  # type: ignore[arg-type]
            [],
            "好的，我明白了，谢谢",
            "不客气。",
            decision,
        )
        self.assertEqual(nodes, [])


if __name__ == "__main__":
    unittest.main()
