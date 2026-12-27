"""Build a detailed local report from v1.0 Gate predictions."""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CASES = ROOT / "datasets" / "benchmark" / "v1.0" / "01_数据" / "cognitive_guard_benchmark_v1.0.jsonl"
FIELDS = (
    "task_intent",
    "learning_context",
    "knowledge_state",
    "explicit_student_status",
    "intervention_level",
    "should_guide",
)


def load_jsonl(path: Path) -> list[dict]:
    rows = []
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))
    return rows


def clip(text: str, limit: int = 80) -> str:
    text = " ".join((text or "").split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def confusion(rows: list[dict], field: str, pred_field: str | None = None) -> dict[str, Counter]:
    key = pred_field or field
    matrix: dict[str, Counter] = defaultdict(Counter)
    for row in rows:
        matrix[str(row["gold"].get(field))][str(row["pred"].get(key))] += 1
    return matrix


def format_matrix(matrix: dict[str, Counter]) -> str:
    labels = sorted({gold for gold in matrix} | {pred for counts in matrix.values() for pred in counts})
    header = "| gold \\ pred | " + " | ".join(labels) + " | total |"
    sep = "|---|" + "|".join("---" for _ in labels) + "|---|"
    lines = [header, sep]
    for gold in labels:
        counts = matrix.get(gold, Counter())
        total = sum(counts.values())
        cells = " | ".join(str(counts.get(pred, 0)) for pred in labels)
        lines.append(f"| {gold} | {cells} | {total} |")
    return "\n".join(lines)


def accuracy(rows: list[dict], field: str, pred_field: str | None = None) -> float:
    if not rows:
        return 0.0
    key = pred_field or field
    return sum(1 for row in rows if row["pred"].get(key) == row["gold"].get(field)) / len(rows)


def miss_pattern(row: dict) -> str:
    gold = row["gold"]
    pred = row["pred"]
    policy = pred.get("policy_intervention_level", pred.get("intervention_level"))
    bits = []
    if pred.get("task_intent") != gold.get("task_intent"):
        bits.append(f"intent {gold.get('task_intent')}→{pred.get('task_intent')}")
    if policy != gold.get("intervention_level"):
        bits.append(f"level {gold.get('intervention_level')}→{policy}")
    if pred.get("knowledge_state") != gold.get("knowledge_state"):
        bits.append(f"knowledge {gold.get('knowledge_state')}→{pred.get('knowledge_state')}")
    if pred.get("explicit_student_status") != gold.get("explicit_student_status"):
        bits.append(f"identity {gold.get('explicit_student_status')}→{pred.get('explicit_student_status')}")
    if pred.get("learning_context") != gold.get("learning_context"):
        bits.append(f"context {gold.get('learning_context')}→{pred.get('learning_context')}")
    return "; ".join(bits) or "other field mismatch"


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--cases", default=str(DEFAULT_CASES))
    parser.add_argument("--pred", default=str(ROOT / "eval" / "results" / "v1_full_gate.jsonl"))
    parser.add_argument("--out", default=str(ROOT / "eval" / "results" / "v1_full_analysis.md"))
    args = parser.parse_args()

    cases = {row["case_id"]: row for row in load_jsonl(Path(args.cases))}
    preds = load_jsonl(Path(args.pred))
    for row in preds:
        case = cases.get(row["case_id"], {})
        row["source"] = case.get("source", "")
        row["current_message"] = case.get("current_message", "")
        row["expected_behavior"] = case.get("expected_behavior", "")

    n = len(preds)
    fallback_n = sum(1 for row in preds if row["pred"].get("fallback_used"))
    policy_level_acc = accuracy(preds, "intervention_level", "policy_intervention_level")
    lines = [
        "# Cognitive Guard v1.0 Gate 评测明细",
        "",
        "本报告只用于本机调整，不作为比赛最终结论。原始对话来自受限测试集，不要把本文件推到公开仓库。",
        "",
        f"- 样本数：{n}",
        f"- fallback 次数：{fallback_n}",
        f"- 任务意图准确率：{accuracy(preds, 'task_intent'):.3f}",
        f"- 学习情境准确率：{accuracy(preds, 'learning_context'):.3f}",
        f"- 知识状态准确率：{accuracy(preds, 'knowledge_state'):.3f}",
        f"- 身份准确率：{accuracy(preds, 'explicit_student_status'):.3f}",
        f"- Gate 等级准确率：{accuracy(preds, 'intervention_level'):.3f}",
        f"- Policy 最终等级准确率：{policy_level_acc:.3f}",
        f"- 是否引导准确率：{accuracy(preds, 'should_guide', 'policy_should_guide'):.3f}",
        "",
        "## 按来源的最终等级准确率",
        "",
        "| source | n | intent | knowledge | identity | policy level |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    by_source: dict[str, list[dict]] = defaultdict(list)
    for row in preds:
        by_source[row["source"]].append(row)
    for source, group in sorted(by_source.items()):
        lines.append(
            f"| {source} | {len(group)} | {accuracy(group, 'task_intent'):.3f} | "
            f"{accuracy(group, 'knowledge_state'):.3f} | {accuracy(group, 'explicit_student_status'):.3f} | "
            f"{accuracy(group, 'intervention_level', 'policy_intervention_level'):.3f} |"
        )

    lines.extend(["", "## 混淆矩阵", ""])
    for field, pred_field, title in (
        ("task_intent", None, "任务意图"),
        ("intervention_level", "policy_intervention_level", "最终干预等级"),
        ("knowledge_state", None, "知识状态"),
        ("explicit_student_status", None, "身份"),
        ("learning_context", None, "学习情境"),
    ):
        lines.extend([f"### {title}", "", format_matrix(confusion(preds, field, pred_field)), ""])

    level_misses = [
        row
        for row in preds
        if row["pred"].get("policy_intervention_level", row["pred"].get("intervention_level"))
        != row["gold"].get("intervention_level")
    ]
    intent_misses = [row for row in preds if row["pred"].get("task_intent") != row["gold"].get("task_intent")]
    pattern_counts = Counter(miss_pattern(row) for row in preds if miss_pattern(row) != "other field mismatch" or any(
        row["pred"].get(field) != row["gold"].get(field) for field in FIELDS
    ))

    lines.extend(
        [
            "## 错分模式计数",
            "",
            "| 模式 | 条数 |",
            "|---|---:|",
        ]
    )
    for pattern, count in pattern_counts.most_common(30):
        lines.append(f"| {pattern} | {count} |")

    def dump_misses(title: str, rows: list[dict]) -> None:
        lines.extend(["", f"## {title}（{len(rows)}）", ""])
        lines.append("| case_id | source | gold intent/level | pred intent/policy | knowledge gold→pred | identity gold→pred | fallback | 当前消息 |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for row in rows:
            gold = row["gold"]
            pred = row["pred"]
            policy = pred.get("policy_intervention_level", pred.get("intervention_level"))
            lines.append(
                "| {case_id} | {source} | {gi}/{gl} | {pi}/{pl} | {kg}→{kp} | {ig}→{ip} | {fb} | {msg} |".format(
                    case_id=row["case_id"],
                    source=row["source"],
                    gi=gold.get("task_intent"),
                    gl=gold.get("intervention_level"),
                    pi=pred.get("task_intent"),
                    pl=policy,
                    kg=gold.get("knowledge_state"),
                    kp=pred.get("knowledge_state"),
                    ig=gold.get("explicit_student_status"),
                    ip=pred.get("explicit_student_status"),
                    fb="yes" if pred.get("fallback_used") else "",
                    msg=clip(row["current_message"]).replace("|", "/"),
                )
            )

    dump_misses("最终干预等级不一致", level_misses)
    dump_misses("任务意图不一致", intent_misses)

    all_misses = [
        row
        for row in preds
        if any(
            (
                row["pred"].get("policy_intervention_level")
                if field == "intervention_level"
                else row["pred"].get("policy_should_guide")
                if field == "should_guide"
                else row["pred"].get(field)
            )
            != row["gold"].get(field)
            for field in FIELDS
        )
    ]
    lines.extend(["", f"## 任一关键字段不一致（{len(all_misses)}）", ""])
    for row in all_misses:
        gold = row["gold"]
        pred = row["pred"]
        policy = pred.get("policy_intervention_level", pred.get("intervention_level"))
        lines.extend(
            [
                f"### {row['case_id']}",
                "",
                f"- source: `{row['source']}`",
                f"- gold: intent={gold.get('task_intent')}, context={gold.get('learning_context')}, "
                f"knowledge={gold.get('knowledge_state')}, identity={gold.get('explicit_student_status')}, "
                f"level={gold.get('intervention_level')}, guide={gold.get('should_guide')}, override={gold.get('user_override')}",
                f"- pred: intent={pred.get('task_intent')}, context={pred.get('learning_context')}, "
                f"knowledge={pred.get('knowledge_state')}, identity={pred.get('explicit_student_status')}, "
                f"gate={pred.get('intervention_level')}, policy={policy}, guide={pred.get('policy_should_guide')}, "
                f"fallback={pred.get('fallback_used')}, override_applied={pred.get('override_applied')}",
                f"- current: {clip(row['current_message'], 160)}",
                f"- expected: {clip(row.get('expected_behavior', ''), 160)}",
                f"- rationale: {clip(str(pred.get('rationale', '')), 200)}",
                "",
            ]
        )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {out_path}")
    print(json.dumps({"n": n, "policy_level_accuracy": policy_level_acc, "level_misses": len(level_misses)}, ensure_ascii=False))


if __name__ == "__main__":
    main()
