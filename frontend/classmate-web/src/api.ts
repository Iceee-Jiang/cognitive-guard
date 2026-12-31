import type { Gate, GateResult, Level, Mode } from "./gate";

export interface ChatHistoryItem {
  role: "user" | "assistant";
  content: string;
}

export interface ChatFile {
  name: string;
  mime: string;
  data: string;
}

export interface ChatResponse {
  reply: string;
  error?: string | null;
  gate_decision?: Partial<Gate> | null;
  policy?: {
    intervention_level: Level;
    should_guide: boolean;
    policy_reason: string;
    override_applied?: boolean;
  } | null;
  files?: ChatFile[];
}

const FALLBACK_GATE: Gate = {
  explicit_student_status: "unknown",
  student_probability: 0.4,
  learning_context: "absent",
  task_intent: "other",
  knowledge_state: "unknown",
  is_learning_mode: false,
  mastery_level: 0,
  intervention_level: "L0",
  should_guide: false,
  checkpoint_question: null,
  rationale: "",
  confidence: 0.4,
};

export function mapGate(data: ChatResponse): Gate {
  const gate = data.gate_decision ?? {};
  const policy = data.policy;
  return {
    ...FALLBACK_GATE,
    ...gate,
    intervention_level: policy?.intervention_level ?? gate.intervention_level ?? "L0",
    should_guide: policy?.should_guide ?? gate.should_guide ?? false,
    rationale: policy?.policy_reason || gate.rationale || data.error || "",
    checkpoint_question: gate.checkpoint_question ?? null,
  };
}

export function toGateResult(data: ChatResponse, topic: string): GateResult {
  const gate = mapGate(data);
  return {
    gate,
    reply: data.reply || data.error || "没有返回内容",
    session: gate.should_guide
      ? { step: 0, mastery: gate.mastery_level, topic: topic.slice(0, 24) }
      : null,
    bypassed: !!data.policy?.override_applied,
  };
}

export async function chatTurn(payload: {
  sessionId: string;
  message: string;
  history: ChatHistoryItem[];
  images: string[];
  files: ChatFile[];
  mode: Mode;
}): Promise<ChatResponse> {
  const response = await fetch("/api/v1/chat", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      session_id: payload.sessionId,
      message: payload.message,
      history: payload.history,
      images: payload.images,
      files: payload.files,
      mode: payload.mode === "direct" ? "raw" : "guard",
    }),
  });
  const data = (await response.json()) as ChatResponse & { detail?: string };
  if (!response.ok) {
    throw new Error(data.detail || data.error || "请求失败");
  }
  return data;
}
