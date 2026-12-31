export type Level = "L0" | "L1" | "L2" | "L3";
export type Mode = "guard" | "direct";

export interface Gate {
  explicit_student_status: "student" | "non_student" | "unknown";
  student_probability: number;
  learning_context: "explicit" | "inferred" | "implicit" | "absent" | "none";
  task_intent:
    | "learning"
    | "verification"
    | "debugging"
    | "creation"
    | "solving"
    | "information"
    | "assessment"
    | "other";
  knowledge_state: "unknown" | "partial" | "confused" | "mastered" | "solid";
  is_learning_mode: boolean;
  mastery_level: number;
  intervention_level: Level;
  should_guide: boolean;
  checkpoint_question: string | null;
  rationale: string;
  confidence: number;
}

export interface Session {
  step: number;
  mastery: number;
  topic: string;
}

export type Owner = "user" | "shared" | "ai";

export interface GateResult {
  gate: Gate;
  reply: string;
  session: Session | null;
  bypassed?: boolean;
  answered?: { stage: number; owner: Owner };
  completed?: boolean;
}

export const LEVELS: Record<Level, { name: string; short: string; desc: string }> = {
  L0: { name: "直接回答", short: "直答", desc: "非学习场景，完整给出答案" },
  L1: { name: "提示讲解", short: "提示", desc: "讲解原理，保留关键推导" },
  L2: { name: "分步引导", short: "引导", desc: "拆解步骤，逐步确认理解" },
  L3: { name: "守护反问", short: "守护", desc: "评估中，仅以提问推动思考" },
};
