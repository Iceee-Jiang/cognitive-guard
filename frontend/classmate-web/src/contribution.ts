import type { GateResult, Level, Owner } from "./gate";

export interface MsgLike {
  id: string;
  role: "user" | "assistant" | "map";
  text: string;
  result?: GateResult;
}

export interface Evidence {
  messageId: string;
  role: "user" | "assistant";
  text: string;
  level?: Level;
  /** Why this message counts as evidence for the stage. */
  tag: string;
}

export type StageOwner = Owner | "pending";

export interface StageResult {
  key: string;
  name: string;
  owner: StageOwner;
  note: string;
  evidence: Evidence[];
}

export interface ContributionMap {
  stages: StageResult[];
  complete: boolean;
  /** 0..1 weighted share of the work the learner produced. */
  userShare: number;
  gaps: string[];
  summary: string;
}

export const STAGES = [
  { key: "understand", name: "理解题意", step: 0 },
  { key: "decompose", name: "目标拆解", step: 1 },
  { key: "algorithm", name: "算法选择", step: 2 },
  { key: "core", name: "核心逻辑", step: null },
  { key: "verify", name: "结果验证", step: 3 },
] as const;

/** Stage key that the checkpoint at `step` feeds into. */
export const stageForStep = (step: number) => STAGES.find((s) => s.step === step)?.key ?? null;

const NOTES: Record<Owner, string> = {
  user: "你的回答包含了这一环节的关键内容。",
  shared: "你给出了部分思路，AI 随后补充完善。",
  ai: "你的回答没有覆盖这一环节，关键内容由 AI 直接提供。",
};

const CORE_KEYWORDS = ["having", "count(", "count (", ">= 3", ">=3"];
const WEIGHT: Record<Owner, number> = { user: 1, shared: 0.5, ai: 0 };
const CN = ["零", "一", "两", "三", "四", "五"];

function ev(m: MsgLike, tag: string): Evidence {
  return {
    messageId: m.id,
    role: m.role === "user" ? "user" : "assistant",
    text: m.text,
    level: m.result?.gate.intervention_level,
    tag,
  };
}

/** Build the human–AI collaboration map for one completed task. */
export function buildMap(msgs: MsgLike[], complete = true): ContributionMap {
  const byStep = new Map<number, { owner: Owner; evidence: Evidence[] }>();

  msgs.forEach((m, i) => {
    const a = m.result?.answered;
    if (m.role !== "assistant" || !a) return;
    const answer = msgs[i - 1];
    const prompt = msgs[i - 2];
    const evidence: Evidence[] = [];
    if (prompt?.role === "assistant") evidence.push(ev(prompt, "AI 提问"));
    if (answer?.role === "user") evidence.push(ev(answer, "你的回答"));
    if (a.owner !== "user") evidence.push(ev(m, a.owner === "ai" ? "AI 给出内容" : "AI 补充"));
    byStep.set(a.stage, { owner: a.owner, evidence });
  });

  const userMsgs = msgs.filter((m) => m.role === "user");
  const done = msgs.find((m) => m.result?.completed);
  const coreByUser = userMsgs.filter((m) =>
    CORE_KEYWORDS.some((k) => m.text.toLowerCase().includes(k)),
  );
  const algoOwner = byStep.get(2)?.owner;

  const stages: StageResult[] = STAGES.map((s) => {
    if (s.step === null) {
      const owner: StageOwner = coreByUser.length
        ? "user"
        : !complete
          ? "pending"
          : algoOwner === "user"
            ? "shared"
            : "ai";
      const evidence = [
        ...coreByUser.map((m) => ev(m, "你写出的逻辑")),
        ...(done ? [ev(done, "最终查询由 AI 给出")] : []),
      ];
      const note =
        owner === "pending"
          ? "任务结束时，根据最终语句由谁写出来判定。"
          : owner === "ai"
            ? "完整的查询语句（GROUP BY + HAVING COUNT）由 AI 在总结中给出，你没有写出过。"
            : owner === "shared"
              ? "你选对了方法，但完整语句由 AI 写出。"
              : NOTES.user;
      return { key: s.key, name: s.name, owner, note, evidence };
    }
    const hit = byStep.get(s.step);
    if (!hit)
      return complete
        ? {
            key: s.key,
            name: s.name,
            owner: "ai",
            note: "这一环节没有经过你的作答。",
            evidence: [],
          }
        : {
            key: s.key,
            name: s.name,
            owner: "pending",
            note: "还没有进行到这一环节。",
            evidence: [],
          };
    return {
      key: s.key,
      name: s.name,
      owner: hit.owner,
      note: NOTES[hit.owner],
      evidence: hit.evidence,
    };
  });

  const gaps = stages.filter((s) => s.owner === "ai").map((s) => s.name);
  const settled = stages.filter((s) => s.owner !== "pending");
  const userShare = settled.length
    ? settled.reduce((n, s) => n + WEIGHT[s.owner as Owner], 0) / settled.length
    : 0;
  const joined =
    gaps.length <= 2
      ? gaps.join("和")
      : `${gaps.slice(0, -1).join("、")}和${gaps[gaps.length - 1]}`;
  const summary = !complete
    ? `任务进行中，已经走完 ${settled.length}/${stages.length} 个环节。${gaps.length ? `其中${joined}主要由 AI 提供。` : "目前都由你完成。"}`
    : gaps.length
      ? `这道题已经完成，但${joined}主要由 AI 提供。你目前还没有独立展示这${CN[gaps.length] ?? gaps.length}项能力。`
      : "这道题已经完成，所有关键环节都由你独立或协作完成。";

  return { stages, complete, userShare, gaps, summary };
}

/* ---------------------------------------------------------------- */
/* Knowledge points: lit only when the learner says them themselves */
/* ---------------------------------------------------------------- */

export interface KnowledgePoint {
  key: string;
  name: string;
  desc: string;
  lit: boolean;
  /** First learner message that named this point. */
  userEvidence?: Evidence;
  /** First AI message that mentioned it (shown when not yet lit). */
  aiEvidence?: Evidence;
}

// Each rule is a list of alternatives; an alternative joined with "+" needs all parts.
const KNOWLEDGE: { key: string; name: string; desc: string; rules: string[] }[] = [
  {
    key: "schema",
    name: "表结构理解",
    desc: "理解 enrollment 中每一行代表一次选课记录。",
    rules: ["每行", "每一行", "一行", "一条记录", "选课记录"],
  },
  {
    key: "groupby",
    name: "GROUP BY 分组",
    desc: "按 student_id 把选课记录分成每个学生一组。",
    rules: ["group by", "分组", "按学生", "按 student", "每个学生"],
  },
  {
    key: "count",
    name: "COUNT 聚合计数",
    desc: "对每一组统计选课数量。",
    rules: ["count", "计数", "统计", "几门", "数量"],
  },
  {
    key: "having",
    name: "HAVING 分组后筛选",
    desc: "对分组后的结果设置条件，例如选课数 ≥ 3。",
    rules: ["having", "分组后筛选", "分组之后筛选", "分组后再筛"],
  },
  {
    key: "where-vs-having",
    name: "WHERE 与 HAVING 的区别",
    desc: "WHERE 作用于分组前的行，HAVING 作用于分组后的结果。",
    rules: ["where+having", "分组前", "分组之前"],
  },
  {
    key: "distinct",
    name: "DISTINCT 去重",
    desc: "同一门课被重复选择时不应重复计数。",
    rules: ["distinct", "去重", "重复"],
  },
  {
    key: "edge",
    name: "边界条件验证",
    desc: "用样例检验恰好三门、重复选课等边界情况。",
    rules: ["边界", "恰好", "样例", "代入", "测试"],
  },
];

const matches = (text: string, rules: string[]) => {
  const t = text.toLowerCase();
  return rules.some((r) => r.split("+").every((part) => t.includes(part)));
};

/** Knowledge point keys named in a piece of text (used for live draft preview). */
export function detectKnowledge(text: string): string[] {
  return KNOWLEDGE.filter((k) => matches(text, k.rules)).map((k) => k.key);
}

export function buildKnowledge(msgs: MsgLike[]): KnowledgePoint[] {
  // Only answers count: skip the opening question that started the task.
  const firstQuestion = msgs.find((m) => m.role === "user");
  return KNOWLEDGE.map((k) => {
    const byUser = msgs.find(
      (m) => m.role === "user" && m !== firstQuestion && matches(m.text, k.rules),
    );
    const byAi = msgs.find((m) => m.role === "assistant" && matches(m.text, k.rules));
    return {
      key: k.key,
      name: k.name,
      desc: k.desc,
      lit: !!byUser,
      userEvidence: byUser ? ev(byUser, "你的回答") : undefined,
      aiEvidence: byAi ? ev(byAi, "AI 提到") : undefined,
    };
  });
}
