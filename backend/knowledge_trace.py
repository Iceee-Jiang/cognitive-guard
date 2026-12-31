"""Extract a chronological mastery trace for the current conversation."""

from __future__ import annotations

import json
import re
from typing import Any

from backend.config import Settings
from backend.model_client import ModelClient, ModelClientError
from backend.multimodal import content_to_text
from backend.schemas import GateDecision

TRACE_PROMPT = """You extract a chronological knowledge trace from one tutoring conversation.
Return ONLY a JSON object: {"nodes":[{"label":"...","status":"mastered"|"needs_support","evidence":"..."}]}

Rules:
- Include only knowledge the student actually engaged with in THIS conversation.
- Keep first-appearance order. If the same point appears again, update its status and keep the original place.
- mastered: the student showed correct understanding or finished that step correctly.
- needs_support: the student is still learning, partial, confused, or has not yet shown mastery.
- Use short Chinese labels, usually 4 to 16 characters.
- Return at most 8 nodes.
- If the latest turn only closes the topic, still return the knowledge nodes from the earlier learning turns.
- Return {"nodes":[]} only when the whole conversation has no learning or verification content.
"""

MAX_NODES = 8
MAX_HISTORY_TURNS = 16


def build_knowledge_trace(
    settings: Settings,
    client: ModelClient,
    history: list[dict[str, Any]],
    message: str,
    reply: str,
    decision: GateDecision | None,
) -> list[dict[str, str]]:
    transcript = _transcript(history, message, reply)
    if not _conversation_has_learning(decision, history, transcript):
        return []
    if not transcript.strip():
        return _heuristic_trace(message, decision)
    if settings.mock_mode or not client.available:
        return _heuristic_trace(message, decision, transcript)
    try:
        raw = client.chat(
            [
                {"role": "system", "content": TRACE_PROMPT},
                {
                    "role": "user",
                    "content": json.dumps(
                        {
                            "knowledge_state": decision.knowledge_state if decision else "unknown",
                            "task_intent": decision.task_intent if decision else "other",
                            "transcript": transcript,
                        },
                        ensure_ascii=False,
                    ),
                },
            ],
            model=settings.gate_model,
            temperature=0.0,
            response_format={"type": "json_object"},
        )
        nodes = parse_trace_nodes(raw)
        if nodes:
            return nodes
    except (ModelClientError, ValueError, TypeError, json.JSONDecodeError):
        pass
    return _heuristic_trace(message, decision, transcript)


def parse_trace_nodes(raw: str) -> list[dict[str, str]]:
    data = json.loads(raw)
    items = data.get("nodes") if isinstance(data, dict) else None
    if not isinstance(items, list):
        return []
    nodes: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in items:
        if not isinstance(item, dict):
            continue
        label = _clean_label(str(item.get("label") or ""))
        if not label or label in seen:
            continue
        status = str(item.get("status") or "").strip()
        if status not in {"mastered", "needs_support"}:
            status = "needs_support"
        evidence = str(item.get("evidence") or "").strip()[:80]
        nodes.append({"label": label, "status": status, "evidence": evidence})
        seen.add(label)
        if len(nodes) >= MAX_NODES:
            break
    return nodes


def _transcript(history: list[dict[str, Any]], message: str, reply: str) -> str:
    lines: list[str] = []
    for item in history[-MAX_HISTORY_TURNS:]:
        role = "学生" if item.get("role") == "user" else "助手"
        text = content_to_text(item.get("content")).strip()
        if text:
            lines.append(f"{role}: {text[:400]}")
    if message.strip():
        lines.append(f"学生: {message.strip()[:400]}")
    if reply.strip():
        lines.append(f"助手: {reply.strip()[:400]}")
    return "\n".join(lines)


def _conversation_has_learning(
    decision: GateDecision | None,
    history: list[dict[str, Any]],
    transcript: str,
) -> bool:
    if decision is not None and (
        decision.is_learning_mode or decision.task_intent in {"learning", "verification"}
    ):
        return True
    return bool(history) and bool(transcript.strip())


def _last_student_topic(transcript: str, current_message: str) -> str:
    current = current_message.strip()
    for line in reversed(transcript.splitlines()):
        if not line.startswith("学生:"):
            continue
        text = line[3:].strip()
        if text and text != current:
            return text
    return ""


def _heuristic_trace(
    message: str,
    decision: GateDecision | None,
    transcript: str = "",
) -> list[dict[str, str]]:
    if decision is None:
        return []
    current_learning = decision.task_intent in {"learning", "verification"} or decision.is_learning_mode
    source = message if current_learning else _last_student_topic(transcript, message)
    if not source:
        return []
    label = _clean_label(source) or "当前知识点"
    status = "mastered" if decision.knowledge_state == "mastered" else "needs_support"
    return [
        {
            "label": label,
            "status": status,
            "evidence": decision.knowledge_state,
        }
    ]


def _clean_label(text: str) -> str:
    compact = re.sub(r"\s+", " ", text).strip()
    compact = re.sub(r"[#*`]+", "", compact)
    if not compact:
        return ""
    return compact[:16]
