import { motion } from "motion/react";
import { ArrowUpRight, Gauge } from "lucide-react";
import { LEVELS, type GateResult, type Owner } from "./gate";
import { LV } from "./levels";
import Press, { SPRING_SOFT } from "./motion";

const INTENT: Record<string, string> = {
  learning: "学习",
  verification: "核对自己的答案",
  debugging: "排错",
  creation: "写作生成",
  solving: "解决问题",
  information: "获取信息",
  assessment: "测评作答",
  other: "其他",
};
const CONTEXT: Record<string, string> = {
  explicit: "明确",
  inferred: "推断",
  implicit: "隐含",
  absent: "无",
  none: "无",
};
const STUDENT: Record<string, string> = { student: "学生", non_student: "非学生", unknown: "未知" };
const KNOWLEDGE: Record<string, string> = {
  unknown: "未知",
  partial: "部分掌握",
  confused: "仍有困惑",
  mastered: "已掌握",
  solid: "扎实",
};

const ANSWERED: Record<Owner, { text: string; cls: string }> = {
  user: { text: "已评估 · 由你完成", cls: "bg-[#b17b7d]/14 text-[#704e52]" },
  shared: { text: "已评估 · 协作完成", cls: "bg-[#d0bab5]/35 text-[#704e52]" },
  ai: { text: "已评估 · 主要由 AI 提供", cls: "bg-[#9da8b5]/25 text-l3" },
};

const pct = (n: number) => `${Math.round(n * 100)}%`;

export interface Turn {
  id: string;
  result: GateResult;
  /** The user message this turn answered. */
  question?: string;
  index: number;
  total: number;
}

/** Gate decision for one turn: level, signals it read, and why. */
export default function TurnJudgement({
  turn,
  onJump,
}: {
  turn: Turn | null;
  onJump: (messageId: string) => void;
}) {
  if (!turn) {
    return (
      <div className="flex h-full flex-col items-center justify-center px-10 text-center">
        <span className="chip flex size-12 items-center justify-center rounded-full text-muted">
          <Gauge className="size-5" />
        </span>
        <div className="mt-4 text-[22px] font-light">本轮判断</div>
        <p className="mt-2 text-[13.5px] leading-relaxed font-light text-muted">
          发送一条消息后，这里会显示 Gate
          对这一轮的判断：干预等级、任务意图、学习情境、身份与掌握状态，以及判定理由。
        </p>
      </div>
    );
  }

  const g = turn.result.gate;
  const lv = LV[g.intervention_level];
  const status = turn.result.answered
    ? ANSWERED[turn.result.answered.owner]
    : { text: "尚未评估", cls: "bg-ink/[0.06] text-muted" };

  const tiles: { label: string; value: string; pct?: number; raw?: string }[] = [
    { label: "任务意图", value: INTENT[g.task_intent] ?? g.task_intent, raw: g.task_intent },
    {
      label: "学习情境",
      value: CONTEXT[g.learning_context] ?? g.learning_context,
      raw: g.learning_context,
    },
    {
      label: "身份判断",
      value: STUDENT[g.explicit_student_status] ?? g.explicit_student_status,
      pct: g.student_probability,
      raw: g.explicit_student_status,
    },
    {
      label: "掌握状态",
      value: KNOWLEDGE[g.knowledge_state] ?? g.knowledge_state,
      pct: g.mastery_level,
      raw: g.knowledge_state,
    },
    { label: "是否引导", value: g.should_guide ? "是" : "否", raw: String(g.should_guide) },
    { label: "判断置信度", value: pct(g.confidence) },
  ];

  return (
    <motion.div
      key={turn.id}
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={SPRING_SOFT}
      className="h-full overflow-y-auto px-6 pt-5 pb-10"
    >
      <div className="flex items-baseline justify-between gap-3">
        <h2 className="text-[24px] font-light tracking-tight">本轮判断</h2>
        <span className="text-[11.5px] text-faint tabular-nums">
          第 {turn.index} / {turn.total} 轮
        </span>
      </div>

      <div className="mt-3 flex flex-wrap items-center gap-2">
        {turn.result.answered && (
          <span className={`rounded-full px-3 py-1 text-[12px] font-medium ${status.cls}`}>
            {status.text}
          </span>
        )}
        <span
          className={`glass-soft inline-flex items-center gap-1.5 rounded-full py-1 pr-3 pl-1 text-[12px] font-medium ${lv.text}`}
        >
          <span
            className={`flex size-5 items-center justify-center rounded-full text-[9px] text-white ${lv.grad}`}
          >
            {g.intervention_level.slice(1)}
          </span>
          {LEVELS[g.intervention_level].desc}
        </span>
      </div>

      {turn.question && (
        <div className="mt-4 flex items-start gap-2 rounded-[16px] bg-white/55 p-3">
          <p className="line-clamp-2 min-w-0 flex-1 text-[12.5px] leading-relaxed text-ink/85">
            <span className="text-muted">针对：</span>
            {turn.question}
          </p>
          <Press
            plain
            onClick={() => onJump(turn.id)}
            title="定位到这一轮回答"
            className="flex shrink-0 items-center gap-0.5 rounded-full px-2 py-0.5 text-[11.5px] text-muted hover:bg-white/70 hover:text-ink"
          >
            原文
            <ArrowUpRight className="size-3" />
          </Press>
        </div>
      )}

      <dl className="mt-4 grid grid-cols-2 gap-2.5">
        {tiles.map((t) => (
          <div key={t.label} className="flex flex-col rounded-[18px] bg-white/50 px-3.5 py-3">
            <dt className="text-[11.5px] text-muted">{t.label}</dt>
            <dd className="mt-1 flex items-baseline justify-between gap-2">
              <span className="text-[16px] leading-tight text-ink">{t.value}</span>
              {t.pct != null && (
                <span className="text-[12px] text-muted tabular-nums">{pct(t.pct)}</span>
              )}
            </dd>
            {t.raw && (
              <span className="mt-auto pt-1.5 font-mono text-[10.5px] text-faint">{t.raw}</span>
            )}
          </div>
        ))}
      </dl>

      <div className="mt-6 text-[15px] font-normal">判定理由</div>
      <p className="mt-2 text-[13.5px] leading-relaxed font-light text-muted">{g.rationale}</p>

      {g.checkpoint_question && (
        <>
          <div className="mt-6 text-[15px] font-normal">检查点</div>
          <p className="mt-2 rounded-[16px] border-l-2 border-[#b17b7d]/60 bg-white/45 py-2.5 pr-3 pl-3.5 text-[13.5px] leading-relaxed">
            {g.checkpoint_question}
          </p>
        </>
      )}
    </motion.div>
  );
}
