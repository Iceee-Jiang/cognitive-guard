import { useEffect, useMemo, useRef, useState } from "react";
import {
  ArrowUp,
  ArrowUpRight,
  Check,
  Copy,
  FileDown,
  FileText,
  Pencil,
  Plus,
  MessageCircleQuestion,
  SquarePen,
  MessagesSquare,
  PanelRight,
  MessageSquarePlus,
  RotateCcw,
  ShieldCheck,
  ShieldOff,
  X,
} from "lucide-react";
import { AnimatePresence, LayoutGroup, motion, MotionConfig } from "motion/react";
import { chatTurn, toGateResult } from "./api";
import { LEVELS, type GateResult, type Mode, type Session } from "./gate";
import { LV } from "./levels";
import Folder from "./Folder";
import Sidebar, { UserAvatar, type ConversationSummary } from "./Sidebar";
import CollabPanel, { type TaskView } from "./ContributionMap";
import TurnJudgement, { type Turn } from "./TurnJudgement";
import ChatOutline from "./ChatOutline";
import { buildKnowledge, buildMap, type ContributionMap as MapData } from "./contribution";
import Press, { enter, SPRING } from "./motion";
import {
  exportConversationPdf,
  exportReplyPdf,
  type ExportMessage,
  type ExportScope,
  type ExportTask,
} from "./exportPdf";
import ExportMenu from "./ExportMenu";
import RichText from "./RichText";

interface Message {
  id: string;
  role: "user" | "assistant" | "map";
  text: string;
  image?: string;
  /** Non-image attachments; only metadata is kept. */
  files?: Attachment[];
  result?: GateResult;
  /** Groups the turns of one guided task so a map can be built when it closes. */
  taskId?: string;
  map?: MapData;
  /** Gate state just before this user turn, so an edit can resume from here. */
  prev?: { session: Session | null; taskId: string | null };
}

interface Attachment {
  name: string;
  size: number;
  mime: string;
  data: string;
}

const fmtSize = (n: number) =>
  n < 1024
    ? `${n} B`
    : n < 1024 ** 2
      ? `${(n / 1024).toFixed(0)} KB`
      : `${(n / 1024 ** 2).toFixed(1)} MB`;

function FileChip({ f, onRemove }: { f: Attachment; onRemove?: () => void }) {
  const ext = f.name.includes(".") ? f.name.split(".").pop()!.toUpperCase().slice(0, 4) : "FILE";
  return (
    <div className="relative flex max-w-[240px] items-center gap-2.5 rounded-[14px] bg-[#fdfaf7]/70 py-2 pr-3 pl-2">
      <span className="flex size-9 shrink-0 items-center justify-center rounded-[10px] bg-[#b17b7d]/12 text-[#704e52]">
        <FileText className="size-[18px]" strokeWidth={1.75} />
      </span>
      <span className="min-w-0 text-left">
        <span className="block truncate text-[12.5px] text-ink">{f.name}</span>
        <span className="block text-[10.5px] text-muted">
          {ext} · {fmtSize(f.size)}
        </span>
      </span>
      {onRemove && (
        <Press
          onClick={onRemove}
          className="absolute -top-1.5 -right-1.5 flex size-5 items-center justify-center rounded-full bg-ink text-paper"
          aria-label={`移除文件：${f.name}`}
        >
          <X className="size-3" />
        </Press>
      )}
    </div>
  );
}

interface Step {
  user: Message;
  assistant: Message;
  map: Message | null;
  session: Session | null;
  taskId: string | null;
}

function historyFrom(messages: Message[]) {
  return messages
    .filter((m) => m.role === "user" || m.role === "assistant")
    .map((m) => ({
      role: m.role as "user" | "assistant",
      content: m.role === "assistant" ? m.result?.reply || m.text : m.text,
    }));
}

/** Send one turn to the Cognitive Guard backend. */
async function advance(
  history: Message[],
  session: Session | null,
  taskId: string | null,
  text: string,
  opts: {
    mode: Mode;
    sessionId: string;
    image?: string;
    files?: Attachment[];
  },
): Promise<Step> {
  const user: Message = {
    id: uid(),
    role: "user",
    text,
    image: opts.image,
    files: opts.files?.length ? opts.files : undefined,
    prev: { session, taskId },
  };
  const data = await chatTurn({
    sessionId: opts.sessionId,
    message: text,
    history: historyFrom(history),
    images: opts.image ? [opts.image] : [],
    files: (opts.files ?? []).map((file) => ({
      name: file.name,
      mime: file.mime,
      data: file.data,
    })),
    mode: opts.mode,
  });
  const result = toGateResult(data, text || "题目");
  const continues = !!session && result.gate.should_guide;
  const tid = continues ? taskId : result.session ? user.id : null;
  user.taskId = tid ?? undefined;
  const assistant: Message = {
    id: uid(),
    role: "assistant",
    text: result.reply,
    result,
    taskId: tid ?? undefined,
  };
  return {
    user,
    assistant,
    map: null,
    session: result.session,
    taskId: result.session ? tid : null,
  };
}

const uid = () => Math.random().toString(36).slice(2, 10);

const SEED_Q =
  "我正在复习数据库考试，选课表 enrollment(student_id, course_id) 中，怎么用 SQL 找出至少选了三门课的学生？";

const SUGGESTIONS = [
  // Z-order in the 2-column grid: L0 → L1 on top, L2 → L3 below
  { level: "L0" as const, text: "工作项目里需要把 CSV 导入 PostgreSQL，最快的命令是什么？" },
  { level: "L1" as const, text: "为什么数据库索引能加快查询速度？" },
  { level: "L2" as const, text: SEED_Q },
  { level: "L3" as const, text: "我正在考试中，限时 20 分钟，第 3 题的答案是什么？" },
];

interface Conversation {
  id: string;
  sessionId: string;
  messages: Message[];
  session: Session | null;
  taskId: string | null;
  updatedAt: number;
  /** Pinned conversations sit at the top of the history. */
  pinned?: boolean;
  title?: string;
}

const SHOWCASE_ID = "showcase-collab-map";
const isShowcase = (c?: Conversation) => c?.id === SHOWCASE_ID;

const STORE_KEY = "cognitive-guard:classmate-conversations:v1";

function blankConversation(): Conversation {
  return {
    id: uid(),
    sessionId: `web-${Date.now()}`,
    messages: [],
    session: null,
    taskId: null,
    updatedAt: Date.now(),
  };
}

/** Every load opens a blank chat; saved history stays in the sidebar. */
function loadConversations(): { convs: Conversation[]; activeId: string } {
  let convs: Conversation[] | null = null;
  try {
    const raw = localStorage.getItem(STORE_KEY);
    if (raw) {
      const data = JSON.parse(raw) as { convs: Conversation[] };
      if (data.convs?.length) convs = data.convs;
    }
  } catch {
    // Corrupt or unavailable storage: start empty.
  }
  const kept = (convs ?? [])
    .filter((c) => c.messages.length)
    .map((c) => ({ ...c, sessionId: c.sessionId || `web-${c.id}` }));
  const fresh = blankConversation();
  return { convs: [fresh, ...kept], activeId: fresh.id };
}

const titleOf = (messages: Message[]) => {
  const first = messages.find((m) => m.role === "user")?.text.trim();
  return first ? (first.length > 28 ? `${first.slice(0, 28)}…` : first) : "新对话";
};

type Phase = "idle" | "gate" | "generate";

export default function App() {
  const initial = useMemo(loadConversations, []);
  const [convs, setConvs] = useState<Conversation[]>(initial.convs);
  const [activeConv, setActiveConv] = useState(initial.activeId);
  const start = initial.convs.find((c) => c.id === initial.activeId)!;
  const [messages, setMessages] = useState<Message[]>(start.messages);
  const [session, setSession] = useState<Session | null>(start.session);
  const [taskId, setTaskId] = useState<string | null>(start.taskId);
  const [sidebarOpen, setSidebarOpen] = useState(() => window.innerWidth >= 1024);
  const [flashId, setFlashId] = useState<string | null>(null);
  const [mode, setMode] = useState<Mode>("guard");
  const [input, setInput] = useState("");
  const [image, setImage] = useState<string | null>(null);
  const [files, setFiles] = useState<Attachment[]>([]);
  const [dragging, setDragging] = useState(false);
  const [phase, setPhase] = useState<Phase>("idle");
  const [inspectorOpen, setInspectorOpen] = useState(false);
  const [panelTab, setPanelTab] = useState<"judge" | "map">("judge");
  // Turn shown in 本轮判断; null follows the latest reply.
  const [inspectId, setInspectId] = useState<string | null>(null);

  const scrollRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);
  const fileRef = useRef<HTMLInputElement>(null);

  const lastAssistantId = [...messages].reverse().find((m) => m.result)?.id;

  // One entry per guided task; in-progress tasks get a live, partial map.
  const tasks: TaskView[] = useMemo(() => {
    const ids = [...new Set(messages.map((m) => m.taskId).filter(Boolean))] as string[];
    return ids.map((id, i) => {
      const msgs = messages.filter((m) => m.taskId === id);
      const done = msgs.find((m) => m.role === "map")?.map;
      return {
        id,
        index: i + 1,
        title: msgs.find((m) => m.role === "user")?.text ?? "",
        status: done ? "done" : id === taskId ? "active" : "stopped",
        map:
          done ??
          buildMap(
            msgs.filter((m) => m.role !== "map"),
            false,
          ),
        knowledge: buildKnowledge(msgs),
      };
    });
  }, [messages, taskId]);

  const outline = useMemo(
    () =>
      messages
        .filter((m) => m.role === "user")
        .map((m) => ({ id: m.id, text: m.text || m.files?.map((f) => f.name).join("、") || "" })),
    [messages],
  );

  const turn: Turn | null = useMemo(() => {
    const replies = messages.filter((m) => m.role === "assistant" && m.result);
    const m = replies.find((x) => x.id === inspectId) ?? replies[replies.length - 1];
    if (!m) return null;
    const idx = messages.indexOf(m);
    return {
      id: m.id,
      result: m.result!,
      question: messages
        .slice(0, idx)
        .reverse()
        .find((x) => x.role === "user")?.text,
      index: replies.indexOf(m) + 1,
      total: replies.length,
    };
  }, [messages, inspectId]);

  // A new reply (or switching chats) returns the judgement view to the latest turn.
  useEffect(() => setInspectId(null), [lastAssistantId]);

  // 本轮判断 follows the question in view: show the reply that question received.
  const followView = (userId: string | null) => {
    const idx = messages.findIndex((m) => m.id === userId);
    if (idx < 0) return;
    const reply = messages.slice(idx + 1).find((m) => m.role !== "map");
    setInspectId(reply?.role === "assistant" && reply.result ? reply.id : null);
  };

  const inspectTurn = (id: string) => {
    setInspectId(id);
    setPanelTab("judge");
    setInspectorOpen(true);
  };

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [messages, phase]);

  useEffect(() => {
    const el = inputRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 200)}px`;
  }, [input]);

  const send = (text = input) => {
    const t = text.trim();
    if ((!t && !image && !files.length) || phase !== "idle") return;
    run(messages, session, taskId, t, image ?? undefined, files);
    setInput("");
    setImage(null);
    setFiles([]);
  };

  /** Rewrite an earlier user message: drop it and everything after, then rerun from there. */
  const editMessage = (id: string, text: string) => {
    const t = text.trim();
    const idx = messages.findIndex((m) => m.id === id);
    if (idx < 0 || !t || phase !== "idle") return;
    const history = messages.slice(0, idx);
    const target = messages[idx];
    // Older saves lack the snapshot; rebuild it by replaying the earlier inputs.
    const prev = target.prev ?? { session: null, taskId: null };
    run(history, prev.session, prev.taskId, t, target.image, target.files);
  };

  const run = async (
    history: Message[],
    fromSession: Session | null,
    fromTask: string | null,
    t: string,
    img?: string,
    attached?: Attachment[],
  ) => {
    const current = convs.find((c) => c.id === activeConv);
    const pendingUser: Message = {
      id: uid(),
      role: "user",
      text: t,
      image: img,
      files: attached?.length ? attached : undefined,
      prev: { session: fromSession, taskId: fromTask },
    };
    setMessages([...history, pendingUser]);
    setSession(fromSession);
    setTaskId(fromTask);
    setPhase(mode === "direct" ? "generate" : "gate");
    try {
      const step = await advance(history, fromSession, fromTask, t, {
        mode,
        sessionId: current?.sessionId || `web-${activeConv}`,
        image: img,
        files: attached,
      });
      setMessages([...history, step.user, step.assistant]);
      setSession(step.session);
      setTaskId(step.taskId);
    } catch (error) {
      const reply = error instanceof Error ? error.message : "请求失败，请确认后端已经启动。";
      setMessages([
        ...history,
        pendingUser,
        { id: uid(), role: "assistant", text: reply },
      ]);
    } finally {
      setPhase("idle");
    }
  };

  // Mirror the live conversation into the list; bump recency only when messages change.
  useEffect(() => {
    setConvs((cs) =>
      cs.map((c) =>
        c.id === activeConv
          ? {
              ...c,
              messages,
              session,
              taskId,
              updatedAt: c.messages === messages ? c.updatedAt : Date.now(),
            }
          : c,
      ),
    );
  }, [messages, session, taskId, activeConv]);

  useEffect(() => {
    try {
      // Drop untouched empty chats other than the open one.
      const keep = convs.filter((c) => c.messages.length || c.id === activeConv);
      localStorage.setItem(STORE_KEY, JSON.stringify({ convs: keep, activeId: activeConv }));
    } catch {
      // Storage full or blocked; history just won't persist.
    }
  }, [convs, activeConv]);

  const load = (c: Conversation) => {
    setActiveConv(c.id);
    setMessages(c.messages);
    setSession(c.session);
    setTaskId(c.taskId);
    setInput("");
    setImage(null);
    setFlashId(null);
    if (window.innerWidth < 1024) setSidebarOpen(false);
  };

  const newConversation = () => {
    if (phase !== "idle") return;
    if (!messages.length) {
      inputRef.current?.focus();
      return;
    }
    const c = blankConversation();
    setConvs((cs) => [c, ...cs.filter((x) => x.messages.length || x.id === activeConv)]);
    load(c);
  };

  const selectConversation = (id: string) => {
    const c = convs.find((x) => x.id === id);
    // The showcase exists to show the map, so open it alongside.
    if (isShowcase(c)) {
      setPanelTab("map");
      setInspectorOpen(true);
    }
    if (!c || id === activeConv || phase !== "idle") return;
    // Leaving an untouched new chat discards it.
    if (!messages.length) setConvs((cs) => cs.filter((x) => x.id !== activeConv));
    load(c);
  };

  const deleteConversation = (id: string) => {
    if (phase !== "idle") return;
    const rest = convs.filter((c) => c.id !== id);
    if (id !== activeConv) {
      setConvs(rest);
      return;
    }
    const next = [...rest].sort((a, b) => b.updatedAt - a.updatedAt)[0] ?? blankConversation();
    setConvs(rest.some((c) => c.id === next.id) ? rest : [next, ...rest]);
    load(next);
  };

  // Pin state doesn't touch recency, so unpinning returns it to its date group.
  const togglePin = (id: string) =>
    setConvs((cs) => cs.map((c) => (c.id === id ? { ...c, pinned: !c.pinned } : c)));

  const summaries: ConversationSummary[] = convs
    .filter((c) => c.messages.length || c.id === activeConv)
    .map((c) => ({
      id: c.id,
      title: c.title ?? titleOf(c.messages),
      pinned: c.pinned,
      showcase: isShowcase(c),
      updatedAt: c.updatedAt,
      lastLevel:
        [...c.messages].reverse().find((m) => m.result)?.result!.gate.intervention_level ?? null,
      guiding: !!c.session,
      empty: !c.messages.length,
    }));

  const exportConversation = (scope: ExportScope) => {
    const status = { done: "已完成", active: "进行中", stopped: "已中断" } as const;
    const legend = [
      { owner: "user", label: "由你完成", color: "#b17b7d" },
      { owner: "shared", label: "协作完成", color: "#d0bab5" },
      { owner: "ai", label: "主要由 AI 提供", color: "#9da8b5" },
      { owner: "pending", label: "待进行", color: "#e8e1e0" },
    ] as const;
    const exportTasks: ExportTask[] = tasks.map((t) => {
      const settled = t.map.stages.some((st) => st.owner !== "pending");
      return {
        index: t.index,
        title: t.title,
        status: status[t.status],
        share: settled ? Math.round(t.map.userShare * 100) : null,
        breakdown: legend.map((l) => ({
          label: l.label,
          color: l.color,
          count: t.map.stages.filter((st) => st.owner === l.owner).length,
        })),
        summary: t.map.summary,
        knowledge: t.knowledge.map((k) => ({
          name: k.name,
          state: k.lit ? "lit" : k.aiEvidence ? "ai" : "none",
          proof: (k.userEvidence ?? k.aiEvidence)?.text,
        })),
      };
    });
    return exportConversationPdf({
      title: convs.find((c) => c.id === activeConv)?.title ?? titleOf(messages),
      scope,
      messages: messages.flatMap((m): ExportMessage[] =>
        m.role === "user"
          ? [
              {
                role: "user" as const,
                text: [
                  m.files?.length ? `[附件] ${m.files.map((f) => f.name).join("、")}` : "",
                  m.text,
                ]
                  .filter(Boolean)
                  .join("\n"),
              },
            ]
          : m.role === "assistant" && m.result
            ? [
                {
                  role: "assistant" as const,
                  text: m.result.reply,
                  level: `${m.result.gate.intervention_level} · ${LEVELS[m.result.gate.intervention_level].name}`,
                  checkpoint: m.result.gate.checkpoint_question || undefined,
                },
              ]
            : [],
      ),
      tasks: exportTasks,
    });
  };

  // Images become the (single) previewed picture; everything else is attached as a file.
  const readDataUrl = (file: File) =>
    new Promise<string>((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(String(reader.result || ""));
      reader.onerror = () => reject(reader.error);
      reader.readAsDataURL(file);
    });

  const onFiles = async (list?: FileList | null) => {
    if (!list) return;
    const others: Attachment[] = [];
    for (const f of Array.from(list)) {
      const data = await readDataUrl(f);
      if (f.type.startsWith("image/")) {
        setImage(data);
      } else {
        others.push({
          name: f.name,
          size: f.size,
          mime: f.type || "text/plain",
          data,
        });
      }
    }
    if (others.length) setFiles((fs) => [...fs, ...others]);
  };

  const jumpTo = (id: string) => {
    document.getElementById(`msg-${id}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
    setFlashId(id);
    // Only the mobile drawer covers the chat; keep the desktop panel open.
    if (window.innerWidth < 1024) setInspectorOpen(false);
    setTimeout(() => setFlashId((f) => (f === id ? null : f)), 1800);
  };

  return (
    <MotionConfig reducedMotion="user">
      <div className="relative flex h-screen overflow-hidden">
        {/* Left rail; expands into the history list */}
        {sidebarOpen && (
          <div
            className="fixed inset-0 z-30 bg-ink/15 backdrop-blur-[2px] lg:hidden"
            onClick={() => setSidebarOpen(false)}
          />
        )}
        <nav
          aria-label="侧栏"
          className={`z-40 flex h-full shrink-0 flex-col overflow-hidden bg-[#fdfaf7]/40 backdrop-blur-[24px] transition-[width] duration-[400ms] ease-[cubic-bezier(0.22,1,0.36,1)] ${
            sidebarOpen
              ? "fixed inset-y-0 left-0 w-[280px] max-w-[85vw] shadow-[0_0_40px_-20px_rgb(74_52_55/0.2)] lg:relative lg:shadow-none"
              : "relative w-[68px]"
          }`}
        >
          {sidebarOpen ? (
            <div className="h-full w-[280px] max-w-[85vw]">
              <Sidebar
                items={summaries}
                activeId={activeConv}
                locked={phase !== "idle"}
                onSelect={selectConversation}
                onNew={newConversation}
                onDelete={deleteConversation}
                onTogglePin={togglePin}
                onClose={() => setSidebarOpen(false)}
              />
            </div>
          ) : (
            <div className="flex h-full flex-col items-center pt-4">
              <div className="glass-dark flex size-10 items-center justify-center rounded-full">
                <ShieldCheck className="size-[18px]" strokeWidth={1.75} />
              </div>
              <div className="mt-6 flex flex-col items-center gap-1.5">
                <RailButton
                  label="新建对话"
                  active={!messages.length}
                  disabled={phase !== "idle"}
                  onClick={newConversation}
                >
                  <SquarePen className="size-5" strokeWidth={1.75} />
                </RailButton>
                <RailButton label="历史对话" onClick={() => setSidebarOpen(true)}>
                  <MessagesSquare className="size-5" strokeWidth={1.75} />
                </RailButton>
              </div>
              <div className="mt-auto pb-4">
                <UserAvatar />
              </div>
            </div>
          )}
        </nav>

        <div className="relative z-10 flex min-w-0 flex-1 flex-col">
          {/* Top bar */}
          <header className="relative z-10 flex h-[72px] shrink-0 items-center gap-4 px-5">
            <div className="flex min-w-0 items-center gap-3">
              <div className="min-w-0 leading-tight">
                <div className="text-[18px] font-normal tracking-tight">Cognitive Guard</div>
                <div className="truncate text-[10px] tracking-[0.14em] text-muted uppercase">
                  Nexus HK · Interpretability & Safety
                </div>
                <a href="/" className="mt-1 block text-[11px] text-muted hover:text-ink">
                  打开原演示界面
                </a>
              </div>
            </div>

            <div className="ml-auto flex items-center gap-2">
              <ExportMenu
                disabled={!messages.length || phase !== "idle"}
                hasMap={tasks.length > 0}
                onExport={exportConversation}
              />
              <Press
                onClick={newConversation}
                disabled={phase !== "idle"}
                title="回到新对话"
                aria-label="回到新对话"
                className="glass flex size-9 disabled:opacity-40 items-center justify-center rounded-[12px] text-muted transition-colors hover:text-ink"
              >
                <RotateCcw className="size-4" />
              </Press>
              <Press
                plain
                ripple={false}
                onClick={() => setInspectorOpen((o) => !o)}
                aria-pressed={inspectorOpen}
                title={inspectorOpen ? "收起分析面板" : "打开本轮判断与协作地图"}
                className={`flex h-9 items-center gap-1.5 rounded-[12px] px-3 text-[12.5px] ring-1 transition-colors duration-200 ${
                  inspectorOpen
                    ? "bg-[#b17b7d]/12 text-[#704e52] ring-[#b17b7d]/35"
                    : "glass text-muted ring-transparent hover:text-ink"
                }`}
              >
                <PanelRight className="size-4" />
                <span className="hidden sm:inline">分析</span>
                {/* Dot hints that a task is being mapped while the panel is closed */}
                {!inspectorOpen && taskId && (
                  <span className="size-1.5 rounded-full bg-[#b17b7d]" />
                )}
              </Press>
            </div>
          </header>

          <div className="relative z-10 flex min-h-0 flex-1">
            {/* Conversation */}
            <main className="flex min-w-0 flex-1 flex-col">
              <div className="relative min-h-0 flex-1">
                <div ref={scrollRef} className="h-full overflow-y-auto">
                  {/*
                    The outline floats at right-3 (12px) with 8px padding and a 16px longest tick,
                    so its left end sits 36px in. 64px of right padding keeps bubbles ≥24px clear
                    at any width; the outline is hidden below md, so the gutter is too.
                  */}
                  <div
                    className={`mx-auto max-w-[760px] px-5 py-8 ${
                      messages.length ? "md:pr-16 md:pl-10" : ""
                    }`}
                  >
                    {messages.length === 0 ? (
                      <Empty onPick={(t) => send(t)} />
                    ) : (
                      <LayoutGroup>
                        <div className="space-y-7">
                          {messages.map((m, idx) =>
                            m.role === "map" ? null : m.role === "user" ? (
                              <motion.div
                                key={m.id}
                                id={`msg-${m.id}`}
                                layout="position"
                                {...enter}
                                style={{ originX: 1, originY: 1 }}
                                className="scroll-mt-6"
                              >
                                <UserBubble
                                  m={m}
                                  flash={flashId === m.id}
                                  locked={phase !== "idle"}
                                  onEdit={(t) => editMessage(m.id, t)}
                                  onInspect={(() => {
                                    // The reply this message received, if it has arrived yet
                                    const reply = messages
                                      .slice(idx + 1)
                                      .find((x) => x.role !== "map");
                                    return reply?.role === "assistant" && reply.result
                                      ? () => inspectTurn(reply.id)
                                      : undefined;
                                  })()}
                                />
                              </motion.div>
                            ) : (
                              <motion.div
                                key={m.id}
                                id={`msg-${m.id}`}
                                layout="position"
                                {...enter}
                                style={{ originX: 0, originY: 0 }}
                              >
                                <AssistantBlock
                                  flash={flashId === m.id}
                                  m={m}
                                  onAnswer={() => inputRef.current?.focus()}
                                  onInspect={() => inspectTurn(m.id)}
                                  isLatest={m.id === lastAssistantId}
                                  question={
                                    messages
                                      .slice(0, idx)
                                      .reverse()
                                      .find((x) => x.role === "user")?.text
                                  }
                                />
                              </motion.div>
                            ),
                          )}
                          <AnimatePresence>
                            {phase !== "idle" && (
                              <motion.div
                                key="pending"
                                initial={{ opacity: 0, scale: 0.8, x: -10 }}
                                animate={{ opacity: 1, scale: 1, x: 0 }}
                                exit={{ opacity: 0, scale: 0.85, transition: { duration: 0.15 } }}
                                transition={SPRING}
                                style={{ originX: 0 }}
                              >
                                <Pending phase={phase} mode={mode} />
                              </motion.div>
                            )}
                          </AnimatePresence>
                        </div>
                      </LayoutGroup>
                    )}
                  </div>
                </div>
                <ChatOutline
                  items={outline}
                  scrollRef={scrollRef}
                  onJump={(id) =>
                    document
                      .getElementById(`msg-${id}`)
                      ?.scrollIntoView({ behavior: "smooth", block: "start" })
                  }
                  onCurrent={followView}
                />
              </div>

              {/* Composer */}
              <div className="shrink-0 px-5 pb-5">
                <div className="mx-auto max-w-[760px]">
                  <div
                    className={`glass relative overflow-hidden rounded-[24px] ring-2 transition-colors ${
                      dragging ? "ring-[#b17b7d]/45" : "ring-transparent"
                    }`}
                    onDragOver={(e) => {
                      if (!e.dataTransfer.types.includes("Files")) return;
                      e.preventDefault();
                      setDragging(true);
                    }}
                    onDragLeave={(e) => {
                      if (!e.currentTarget.contains(e.relatedTarget as Node)) setDragging(false);
                    }}
                    onDrop={(e) => {
                      e.preventDefault();
                      setDragging(false);
                      onFiles(e.dataTransfer.files);
                    }}
                  >
                    {dragging && (
                      <div className="pointer-events-none absolute inset-0 z-10 flex items-center justify-center rounded-[24px] bg-white/60 text-[13px] text-[#704e52] backdrop-blur-sm">
                        松开即可上传文件
                      </div>
                    )}
                    <AnimatePresence>
                      {(image || files.length > 0) && (
                        <motion.div
                          className="px-3 pt-3"
                          initial={{ opacity: 0, scale: 0.6, y: 10 }}
                          animate={{ opacity: 1, scale: 1, y: 0 }}
                          exit={{ opacity: 0, scale: 0.6, transition: { duration: 0.15 } }}
                          transition={SPRING}
                          style={{ originX: 0, originY: 1 }}
                        >
                          <div className="flex flex-wrap items-center gap-2.5">
                            {image && (
                              <div className="relative inline-block">
                                <img
                                  src={image}
                                  alt="待发送题目"
                                  className="h-16 rounded-xl object-cover"
                                />
                                <Press
                                  onClick={() => setImage(null)}
                                  className="absolute -top-1.5 -right-1.5 flex size-5 items-center justify-center rounded-full bg-ink text-paper"
                                  aria-label="移除图片"
                                >
                                  <X className="size-3" />
                                </Press>
                              </div>
                            )}
                            {files.map((f, i) => (
                              <FileChip
                                key={`${f.name}-${i}`}
                                f={f}
                                onRemove={() => setFiles((fs) => fs.filter((_, j) => j !== i))}
                              />
                            ))}
                          </div>
                        </motion.div>
                      )}
                    </AnimatePresence>
                    <textarea
                      ref={inputRef}
                      value={input}
                      onChange={(e) => setInput(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                          e.preventDefault();
                          send();
                        }
                      }}
                      rows={1}
                      placeholder={
                        session ? "回答检查点问题，或提出新问题…" : "输入问题，或上传文件…"
                      }
                      className="block min-h-[64px] w-full resize-none bg-transparent px-5 pt-4 pb-1 text-[15px] leading-relaxed outline-none placeholder:text-faint"
                    />
                    <div className="flex items-center gap-2 px-3.5 pt-2 pb-3.5">
                      <input
                        ref={fileRef}
                        type="file"
                        multiple
                        hidden
                        onChange={(e) => {
                          onFiles(e.target.files);
                          e.target.value = "";
                        }}
                      />
                      {/* Toggle chips: tinted when on, outlined when off */}
                      <Press
                        role="switch"
                        aria-checked={mode === "guard"}
                        title={mode === "guard" ? "已开启 · 先判断再回答" : "已关闭 · 直接回答"}
                        onClick={() => setMode((m) => (m === "guard" ? "direct" : "guard"))}
                        ripple={false}
                        plain
                        className={`flex h-9 items-center gap-1.5 rounded-[12px] px-3.5 text-[13px] font-medium ring-1 transition-colors duration-200 ${
                          mode === "guard"
                            ? "bg-[#b17b7d]/12 text-[#704e52] ring-[#b17b7d]/35"
                            : "text-muted ring-ink/12 hover:text-ink"
                        }`}
                      >
                        <ShieldCheck className="size-4" strokeWidth={1.9} />
                        Cognitive Guard
                      </Press>
                      <Press
                        plain
                        onClick={() => fileRef.current?.click()}
                        title="上传文件（也可拖入输入框）"
                        aria-label="上传文件"
                        className="ml-auto flex size-9 items-center justify-center rounded-full border border-ink/20 text-ink/55 transition-colors hover:border-ink/35 hover:text-ink/80"
                      >
                        <Plus className="size-[18px]" strokeWidth={2} />
                      </Press>
                      <Press
                        onClick={() => send()}
                        disabled={(!input.trim() && !image && !files.length) || phase !== "idle"}
                        className="ml-1 flex size-9 items-center justify-center rounded-full bg-[#b17b7d] text-white transition-colors hover:bg-[#9c6a6c] disabled:opacity-45"
                        aria-label="发送"
                      >
                        <ArrowUp className="size-4" />
                      </Press>
                    </div>
                  </div>
                  <p className="mt-2.5 text-center text-[11.5px] text-muted/80">
                    {mode === "guard"
                      ? "先判断当前任务，再决定直接回答还是引导思考 · Enter 发送，Shift + Enter 换行"
                      : "直接回答模式：Gate 判断已关闭"}
                  </p>
                </div>
              </div>
            </main>

            {/* Inspector */}
            {inspectorOpen && (
              <div
                className="fixed inset-0 z-30 bg-ink/15 backdrop-blur-[2px] lg:hidden"
                onClick={() => setInspectorOpen(false)}
              />
            )}
            <aside
              className={`glass fixed inset-y-3 right-3 z-40 w-[400px] max-w-[90vw] shrink-0 overflow-hidden rounded-[28px] transition-[transform,width,margin,opacity] duration-[450ms] ease-[cubic-bezier(0.22,1,0.36,1)] lg:static lg:z-auto lg:mb-4 lg:translate-x-0 ${
                inspectorOpen
                  ? "translate-x-0 lg:mr-4 lg:w-[420px]"
                  : "translate-x-[110%] lg:mr-0 lg:w-0 lg:border-0 lg:opacity-0 lg:shadow-none"
              }`}
              aria-hidden={!inspectorOpen}
            >
              {/* Fixed-width inner so content doesn't reflow while the panel slides */}
              <div className="h-full w-[400px] max-w-[90vw] lg:w-[420px] lg:max-w-none">
                <div className="flex h-full flex-col">
                  <div className="flex shrink-0 items-center gap-2 px-5 pt-5">
                    <LayoutGroup id="panel-tabs">
                      <div role="tablist" className="neu-inset flex flex-1 rounded-[14px] p-1">
                        {(
                          [
                            ["judge", "本轮判断"],
                            ["map", "协作地图"],
                          ] as const
                        ).map(([key, label]) => (
                          <button
                            key={key}
                            role="tab"
                            aria-selected={panelTab === key}
                            onClick={() => setPanelTab(key)}
                            className={`relative flex h-8 flex-1 items-center justify-center gap-1.5 rounded-[11px] text-[12.5px] transition-colors duration-200 ${
                              panelTab === key ? "text-[#704e52]" : "text-muted hover:text-ink"
                            }`}
                          >
                            {panelTab === key && (
                              <motion.span
                                layoutId="panel-tab"
                                className="absolute inset-0 rounded-[11px] bg-[#fdfaf7]/90"
                                transition={{
                                  type: "tween",
                                  duration: 0.25,
                                  ease: [0.22, 1, 0.36, 1],
                                }}
                              />
                            )}
                            <span className="relative">{label}</span>
                            {key === "map" && panelTab !== "map" && taskId && (
                              <span className="relative size-1.5 rounded-full bg-[#b17b7d]" />
                            )}
                          </button>
                        ))}
                      </div>
                    </LayoutGroup>
                    <Press
                      plain
                      ripple={false}
                      onClick={() => setInspectorOpen(false)}
                      aria-label="关闭分析面板"
                      className="chip flex size-9 shrink-0 items-center justify-center rounded-full text-muted hover:text-ink"
                    >
                      <PanelRight className="size-4" />
                    </Press>
                  </div>
                  <div className="min-h-0 flex-1">
                    {panelTab === "judge" ? (
                      <TurnJudgement turn={turn} onJump={jumpTo} />
                    ) : (
                      <CollabPanel
                        tasks={tasks}
                        onJump={jumpTo}
                        // Live preview: the checkpoint being answered and the unsent draft
                        live={
                          session && mode === "guard" && taskId
                            ? { taskId, step: session.step, draft: input }
                            : null
                        }
                      />
                    )}
                  </div>
                </div>
              </div>
            </aside>
          </div>
        </div>
      </div>
    </MotionConfig>
  );
}

/** Icon button in the collapsed left rail. */
function RailButton({
  label,
  active,
  disabled,
  onClick,
  children,
}: {
  label: string;
  active?: boolean;
  disabled?: boolean;
  onClick: () => void;
  children: React.ReactNode;
}) {
  return (
    <Press
      plain
      ripple={false}
      onClick={onClick}
      disabled={disabled}
      title={label}
      aria-label={label}
      className={`flex size-12 items-center justify-center rounded-full transition-colors hover:bg-ink/[0.06] hover:text-ink disabled:opacity-40 ${
        active ? "bg-ink/[0.07] text-ink" : "text-ink/75"
      }`}
    >
      {children}
    </Press>
  );
}

function UserBubble({
  m,
  flash,
  locked,
  onEdit,
  onInspect,
}: {
  m: Message;
  flash: boolean;
  locked: boolean;
  onEdit: (text: string) => void;
  /** Opens this turn's gate judgement; absent until the reply arrives. */
  onInspect?: () => void;
}) {
  const [editing, setEditing] = useState(false);
  const [draft, setDraft] = useState(m.text);
  const [copied, setCopied] = useState(false);
  const areaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const el = areaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 240)}px`;
  }, [draft, editing]);

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(m.text);
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // Clipboard blocked (e.g. insecure context); nothing useful to show.
    }
  };

  const submit = () => {
    if (!draft.trim() || locked) return;
    setEditing(false);
    if (draft.trim() !== m.text) onEdit(draft);
  };

  if (editing) {
    return (
      <div className="flex justify-end">
        <div className="glass w-full max-w-[85%] rounded-[24px] p-3">
          <textarea
            ref={areaRef}
            autoFocus
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
                e.preventDefault();
                submit();
              }
              if (e.key === "Escape") setEditing(false);
            }}
            onFocus={(e) => e.currentTarget.setSelectionRange(draft.length, draft.length)}
            rows={1}
            className="block w-full resize-none bg-transparent px-2 py-1.5 text-[15px] leading-relaxed outline-none"
          />
          <div className="mt-2 flex items-center justify-end gap-2">
            <span className="mr-auto px-2 text-[11.5px] text-faint">将从这条消息开始重新生成</span>
            <Press
              plain
              ripple={false}
              onClick={() => setEditing(false)}
              className="h-8 rounded-full px-3.5 text-[12.5px] text-muted ring-1 ring-ink/12 transition-colors hover:text-ink"
            >
              取消
            </Press>
            <Press
              plain
              onClick={submit}
              disabled={!draft.trim() || locked}
              className="h-8 rounded-full bg-[#b17b7d] px-3.5 text-[12.5px] font-medium text-white transition-colors hover:bg-[#9c6a6c] disabled:opacity-45"
            >
              发送
            </Press>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="group flex flex-col items-end">
      <div
        role={onInspect ? "button" : undefined}
        tabIndex={onInspect ? 0 : undefined}
        title={onInspect ? "查看本轮判断" : undefined}
        onClick={() => {
          // Don't hijack text selection
          if (window.getSelection()?.toString()) return;
          onInspect?.();
        }}
        onKeyDown={(e) => {
          if (onInspect && (e.key === "Enter" || e.key === " ")) {
            e.preventDefault();
            onInspect();
          }
        }}
        className={`${onInspect ? "cursor-pointer hover:bg-[#e6d3cf]" : ""} max-w-[85%] rounded-[24px] rounded-br-lg bg-[#ecdcd8] px-5 py-3.5 text-[15px] leading-relaxed text-[#4a3437] whitespace-pre-wrap transition-[background-color,box-shadow] duration-300 ${flash ? "ring-2 ring-[#b17b7d]/50" : ""}`}
      >
        {m.image && <img src={m.image} alt="题目图片" className="mb-2 max-h-48 rounded-lg" />}
        {m.files?.length ? (
          <div className={`flex flex-wrap justify-end gap-2 ${m.text ? "mb-2" : ""}`}>
            {m.files.map((f, i) => (
              <FileChip key={`${f.name}-${i}`} f={f} />
            ))}
          </div>
        ) : null}
        {m.text}
      </div>
      {/* Hover actions, revealed under the bubble */}
      <div className="mt-1 flex items-center gap-0.5 opacity-0 transition-opacity duration-200 group-focus-within:opacity-100 group-hover:opacity-100">
        <button
          onClick={copy}
          title={copied ? "已复制" : "复制"}
          aria-label="复制消息"
          className="flex size-8 items-center justify-center rounded-full text-muted transition-colors hover:bg-white/60 hover:text-ink"
        >
          {copied ? <Check className="size-4" /> : <Copy className="size-4" />}
        </button>
        <button
          onClick={() => {
            setDraft(m.text);
            setEditing(true);
          }}
          disabled={locked}
          title="编辑"
          aria-label="编辑消息"
          className="flex size-8 items-center justify-center rounded-full text-muted transition-colors hover:bg-white/60 hover:text-ink disabled:opacity-40"
        >
          <Pencil className="size-4" />
        </button>
      </div>
    </div>
  );
}

function AssistantBlock({
  flash,
  m,
  onAnswer,
  isLatest,
  question,
  onInspect,
}: {
  flash: boolean;
  m: Message;
  onAnswer: () => void;
  onInspect: () => void;
  isLatest: boolean;
  question?: string;
}) {
  const r = m.result!;
  const level = r.gate.intervention_level;
  const lv = LV[level];
  const [copied, setCopied] = useState(false);
  const [exporting, setExporting] = useState(false);
  const checkpoint = r.gate.checkpoint_question || undefined;

  const copy = async () => {
    try {
      await navigator.clipboard.writeText(
        checkpoint ? `${r.reply}\n\n检查点：${checkpoint}` : r.reply,
      );
      setCopied(true);
      setTimeout(() => setCopied(false), 1500);
    } catch {
      // Clipboard blocked (e.g. insecure context); nothing useful to show.
    }
  };

  const action =
    "flex h-8 items-center gap-1.5 rounded-full px-2.5 text-[12px] text-muted transition-colors hover:bg-white/60 hover:text-ink";

  return (
    <div className="group">
      <div
        className={`glass rounded-[24px] p-5 transition-shadow duration-300 ${flash ? "ring-2 ring-[#b17b7d]/50" : ""}`}
      >
        <button
          onClick={onInspect}
          title="查看本轮判断"
          className={`glass-soft mb-3 inline-flex items-center gap-2 rounded-[10px] py-1 pr-3 pl-1.5 text-[12px] font-medium transition-colors hover:bg-[#fdfaf7]/80 ${lv.text}`}
        >
          <span
            className={`size-5 rounded-full ${lv.grad} flex items-center justify-center text-[9px] text-white`}
          >
            {level.slice(1)}
          </span>
          {r.bypassed && <ShieldOff className="size-3" />}
          {level} · {LEVELS[level].name}
        </button>
        <RichText text={r.reply} />
        {r.gate.checkpoint_question && isLatest && (
          <motion.div
            initial={{ opacity: 0, y: 12, scale: 0.94 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            transition={{ ...SPRING, delay: 0.18 }}
            className="glass-soft mt-4 flex items-start gap-3 rounded-2xl p-3.5"
          >
            <MessageCircleQuestion className={`mt-0.5 size-[18px] shrink-0 ${lv.text}`} />
            <div className="flex-1">
              <div className="text-[11.5px] tracking-[0.08em] text-muted uppercase">检查点</div>
              <div className="mt-0.5 text-[14.5px]">{r.gate.checkpoint_question}</div>
            </div>
            <Press
              onClick={onAnswer}
              className="chip shrink-0 self-center rounded-full px-4 py-1.5 text-[12.5px] font-medium hover:bg-white/80"
            >
              作答
            </Press>
          </motion.div>
        )}
      </div>
      {/* Revealed on hover (or keyboard focus) only */}
      <div className="mt-1 flex items-center gap-0.5 pl-1 opacity-0 transition-opacity duration-200 group-focus-within:opacity-100 group-hover:opacity-100">
        <button onClick={copy} aria-label="复制回答" title="复制" className={action}>
          {copied ? <Check className="size-4" /> : <Copy className="size-4" />}
          {copied ? "已复制" : "复制"}
        </button>
        <button
          onClick={async () => {
            setExporting(true);
            try {
              await exportReplyPdf({
                question,
                reply: r.reply,
                level: `${level} · ${LEVELS[level].name}`,
                checkpoint,
              });
            } catch (err) {
              console.error("PDF export failed", err);
            } finally {
              setExporting(false);
            }
          }}
          disabled={exporting}
          aria-label="导出为 PDF"
          title="导出为 PDF"
          className={action}
        >
          <FileDown className={`size-4 ${exporting ? "animate-pulse" : ""}`} />
          {exporting ? "导出中…" : "导出 PDF"}
        </button>
      </div>
    </div>
  );
}

function Pending({ phase, mode }: { phase: Phase; mode: Mode }) {
  const steps =
    mode === "direct"
      ? [["generate", "主模型生成"]]
      : [
          ["gate", "Gate 判断任务"],
          ["generate", "主模型生成"],
        ];
  return (
    <div className="glass-soft inline-flex items-center gap-4 rounded-full px-4 py-2 text-[13px]">
      {steps.map(([k, label]) => {
        const active = phase === k;
        const done = k === "gate" && phase === "generate";
        return (
          <span
            key={k}
            className={`flex items-center gap-2 ${active ? "text-ink" : done ? "text-l0" : "text-faint"}`}
          >
            <span
              className={`size-1.5 rounded-full ${active ? "animate-pulse bg-accent" : done ? "bg-l0" : "bg-faint/50"}`}
            />
            {label}
            {active && "…"}
          </span>
        );
      })}
    </div>
  );
}

function Empty({ onPick }: { onPick: (t: string) => void }) {
  return (
    <div className="pt-[5vh]">
      <h1 className="text-[36px] leading-tight font-extralight tracking-tight">
        先判断任务，
        <br />
        <span className="text-muted">再决定回答还是引导。</span>
      </h1>
      <p className="mt-3 max-w-md text-[14.5px] leading-relaxed font-light text-muted">
        Gate 会识别身份、学习情境与掌握程度，为每一轮对话选择合适的干预等级。试试下面的示例：
      </p>
      <div className="mt-6 grid gap-4 sm:grid-cols-2">
        {SUGGESTIONS.map((s, i) => (
          <button
            key={s.text}
            onClick={() => onPick(s.text)}
            className="block h-full w-full text-left"
          >
            <Folder
              delay={0.05 + i * 0.07}
              tint={s.level === "L3" ? "red" : s.level === "L0" ? "blue" : "violet"}
              className="h-full"
            >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="text-[15px] font-normal">{LEVELS[s.level].name}</div>
                  <p className="mt-1 line-clamp-2 min-h-[3.25em] text-[12.5px] leading-relaxed font-light text-muted">
                    {s.text}
                  </p>
                </div>
              </div>
              <div className="mt-auto flex items-center justify-between pt-3">
                <span className={`text-[11px] font-medium ${LV[s.level].text}`}>
                  预期 {s.level}
                </span>
                <span className="chip flex size-8 items-center justify-center rounded-full text-muted">
                  <ArrowUpRight className="size-3.5" />
                </span>
              </div>
            </Folder>
          </button>
        ))}
      </div>
    </div>
  );
}
