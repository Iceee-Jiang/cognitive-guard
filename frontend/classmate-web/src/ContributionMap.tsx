import { useEffect, useRef, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { ArrowUpRight, Check, ChevronDown, PanelRight, Waypoints } from "lucide-react";
import {
  detectKnowledge,
  type ContributionMap as MapData,
  type KnowledgePoint,
  type StageOwner,
} from "./contribution";
import Press, { SPRING, SPRING_SOFT } from "./motion";

export interface TaskView {
  id: string;
  index: number;
  title: string;
  status: "done" | "active" | "stopped";
  knowledge: KnowledgePoint[];
  map: MapData;
}

const STATUS = {
  done: "已完成",
  active: "进行中",
  stopped: "已中断",
};

/** Right-hand panel: the human–AI collaboration map for each task in the session. */
export interface LiveState {
  taskId: string;
  /** Checkpoint currently being answered. */
  step: number;
  /** Unsent text in the composer. */
  draft: string;
}

export default function CollabPanel({
  tasks,
  onJump,
  live,
  onClose,
}: {
  tasks: TaskView[];
  onJump: (messageId: string) => void;
  live: LiveState | null;
  /** Omit when the host renders its own close control. */
  onClose?: () => void;
}) {
  const close = onClose && (
    <Press
      plain
      ripple={false}
      onClick={onClose}
      aria-label="关闭协作地图"
      className="chip flex size-9 shrink-0 items-center justify-center rounded-full text-muted hover:text-ink"
    >
      <PanelRight className="size-4" />
    </Press>
  );
  const [taskId, setTaskId] = useState<string | null>(null);
  const task = tasks.find((t) => t.id === taskId) ?? tasks[tasks.length - 1];

  // Follow the newest task as it appears.
  const latest = tasks[tasks.length - 1]?.id;
  useEffect(() => setTaskId(null), [latest]);

  if (!task) {
    return (
      <div className="relative flex h-full flex-col items-center justify-center px-10 text-center">
        {close && <div className="absolute top-5 right-5">{close}</div>}
        <span className="chip flex size-12 items-center justify-center rounded-full text-muted">
          <Waypoints className="size-5" />
        </span>
        <div className="mt-4 text-[22px] font-light">人机协作地图</div>
        <p className="mt-2 text-[13.5px] leading-relaxed font-light text-muted">
          开始一道需要引导的题目后，这里会实时记录你在回答中说出了哪些知识点，并在任务结束时给出你的认知贡献。
        </p>
      </div>
    );
  }

  return (
    <div className="flex h-full flex-col overflow-y-auto px-6 pt-5 pb-10">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-[24px] font-light tracking-tight">人机协作地图</h2>
        <div className="flex items-center gap-2">
          <span
            className={`chip rounded-full px-3 py-1 text-[11px] ${
              task.status === "done" ? "text-[#704e52]" : "text-muted"
            }`}
          >
            {STATUS[task.status]}
          </span>
          {close}
        </div>
      </div>

      {tasks.length > 1 && (
        <div className="mt-4 flex flex-wrap gap-1.5">
          {tasks.map((t) => (
            <Press
              key={t.id}
              plain
              ripple={false}
              onClick={() => setTaskId(t.id)}
              className={`rounded-full px-3 py-1 text-[12px] ring-1 transition-colors ${
                t.id === task.id
                  ? "bg-[#b17b7d]/12 text-[#704e52] ring-[#b17b7d]/35"
                  : "text-muted ring-ink/10 hover:text-ink"
              }`}
            >
              任务 {t.index}
            </Press>
          ))}
        </div>
      )}

      <p className="mt-3 line-clamp-2 text-[13px] leading-relaxed font-light text-muted">
        {task.title}
      </p>

      <Summary key={task.id} map={task.map} />
      <Knowledge
        key={`${task.id}-kp`}
        points={task.knowledge}
        draft={live && live.taskId === task.id ? live.draft : ""}
        onJump={onJump}
      />
    </div>
  );
}

const SLICES: { owner: StageOwner; label: string; fill: string; dot: string }[] = [
  { owner: "user", label: "由你完成", fill: "#b17b7d", dot: "bg-[#b17b7d]" },
  { owner: "shared", label: "协作完成", fill: "#d0bab5", dot: "bg-[#d0bab5]" },
  { owner: "ai", label: "主要由 AI 提供", fill: "#9da8b5", dot: "bg-[#9da8b5]" },
  {
    owner: "pending",
    label: "待进行",
    fill: "rgb(255 255 255 / 0.55)",
    dot: "bg-white ring-1 ring-ink/10",
  },
];

/** Pie of stage ownership; slices are separated by thin pearl gaps. */
function Pie({ counts, total }: { counts: number[]; total: number }) {
  const R = 46;
  let angle = -Math.PI / 2;
  const point = (a: number) => `${50 + R * Math.cos(a)},${50 + R * Math.sin(a)}`;
  const slices = counts.map((n, i) => {
    const sweep = (n / total) * Math.PI * 2;
    const start = angle;
    angle += sweep;
    if (!n) return null;
    const d =
      n === total
        ? `M50,${50 - R} A${R},${R} 0 1 1 49.99,${50 - R} Z`
        : `M50,50 L${point(start)} A${R},${R} 0 ${sweep > Math.PI ? 1 : 0} 1 ${point(angle)} Z`;
    return { d, fill: SLICES[i].fill, key: SLICES[i].owner };
  });
  return (
    <motion.svg
      key={counts.join("-")}
      viewBox="0 0 100 100"
      className="size-[124px] shrink-0"
      initial={{ rotate: -40, scale: 0.85, opacity: 0 }}
      animate={{ rotate: 0, scale: 1, opacity: 1 }}
      transition={SPRING_SOFT}
    >
      {slices.map(
        (sl) =>
          sl && (
            <path
              key={sl.key}
              d={sl.d}
              fill={sl.fill}
              stroke="rgb(250 244 240 / 0.95)"
              strokeWidth="1.6"
              strokeLinejoin="round"
            />
          ),
      )}
    </motion.svg>
  );
}

function Summary({ map }: { map: MapData }) {
  const settled = map.stages.filter((s) => s.owner !== "pending").length;
  const counts = SLICES.map((sl) => map.stages.filter((s) => s.owner === sl.owner).length);
  const parts = map.gaps.length
    ? map.summary.split(new RegExp(`(${map.gaps.join("|")})`))
    : [map.summary];
  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      transition={SPRING_SOFT}
      className="pocket relative mt-4 shrink-0 overflow-hidden rounded-[22px] p-5"
    >
      <div className="relative">
        <div className="flex items-center gap-5">
          <Pie counts={counts} total={map.stages.length} />
          <div className="min-w-0 flex-1">
            <div className="text-[12px] text-muted">你的认知贡献</div>
            <div className="mt-0.5 flex items-baseline gap-0.5">
              <span className="text-[40px] leading-none font-extralight tracking-tight tabular-nums">
                {settled ? Math.round(map.userShare * 100) : "–"}
              </span>
              {settled > 0 && <span className="text-[13px] font-light text-muted">%</span>}
            </div>
            <ul className="mt-3 space-y-1">
              {SLICES.map((sl, i) =>
                counts[i] ? (
                  <li key={sl.owner} className="flex items-center gap-2 text-[11.5px] text-muted">
                    <span className={`size-2 shrink-0 rounded-full ${sl.dot}`} />
                    <span className="flex-1">{sl.label}</span>
                    <span className="text-ink/70 tabular-nums">{counts[i]} 项</span>
                  </li>
                ) : null,
              )}
            </ul>
          </div>
        </div>

        <p className="mt-4 text-[14px] leading-relaxed">
          {parts.map((part, i) =>
            map.gaps.includes(part) ? (
              <span
                key={i}
                className="font-medium text-l3 underline decoration-l3/30 decoration-dashed underline-offset-4"
              >
                {part}
              </span>
            ) : (
              <span key={i}>{part}</span>
            ),
          )}
        </p>
      </div>
    </motion.div>
  );
}

/** Knowledge flow: each point lights up only once the learner names it themselves. */
function Knowledge({
  points,
  draft,
  onJump,
}: {
  points: KnowledgePoint[];
  draft: string;
  onJump: (id: string) => void;
}) {
  const [open, setOpen] = useState<string | null>(null);
  const incoming = new Set(draft.trim() ? detectKnowledge(draft) : []);
  const lit = points.filter((p) => p.lit).length;

  // When a point lights up after an answer, open it so its evidence shows right away.
  const prev = useRef(points.map((p) => p.lit));
  useEffect(() => {
    const fresh = points.find((p, i) => p.lit && !prev.current[i]);
    prev.current = points.map((p) => p.lit);
    if (fresh) setOpen(fresh.key);
  }, [points]);

  return (
    <section className="mt-6 shrink-0">
      <div className="flex items-baseline justify-between">
        <div className="text-[15px] font-normal">知识点掌握</div>
        <span className="text-[11.5px] text-muted tabular-nums">
          已点亮 <span className="text-ink">{lit}</span> / {points.length}
        </span>
      </div>
      <p className="mt-0.5 text-[11.5px] font-light text-faint">
        只有你在回答里自己说出的知识点才会被点亮
      </p>

      <ol className="relative mt-4">
        {points.map((p, i) => {
          const active = open === p.key;
          const last = i === points.length - 1;
          const pending = !p.lit && incoming.has(p.key);
          const proof = p.userEvidence ?? p.aiEvidence;
          const status = p.lit
            ? { text: "已点亮", tone: "text-[#704e52]" }
            : pending
              ? { text: "输入中 · 发送后将点亮", tone: "text-[#704e52]" }
              : p.aiEvidence
                ? { text: "仅 AI 提到", tone: "text-l3" }
                : { text: "尚未涉及", tone: "text-faint" };
          return (
            <li key={p.key} className="relative pl-14">
              {/* Connector: solid once this point is lit */}
              {!last && (
                <span
                  className={`absolute top-11 bottom-0 left-[21px] border-l ${
                    p.lit ? "border-solid border-[#b17b7d]/45" : "border-dashed border-ink/20"
                  }`}
                />
              )}
              {pending && (
                // Breathing halo: the draft already names this point
                <motion.span
                  aria-hidden
                  className="absolute top-0 left-0 size-11 rounded-full bg-[#b17b7d]/25"
                  animate={{ scale: [1, 1.45], opacity: [0.6, 0] }}
                  transition={{ duration: 1.6, repeat: Infinity, ease: "easeOut" }}
                />
              )}
              <motion.span
                // Re-mount on state change so a newly lit point pops in
                key={`${p.lit}-${pending}`}
                initial={{ scale: 0.4, opacity: 0 }}
                animate={{ scale: active ? 1.08 : 1, opacity: 1 }}
                transition={SPRING}
                className={`absolute top-0 left-0 flex size-11 items-center justify-center rounded-full text-[12px] font-medium ${
                  p.lit
                    ? "bg-[#b17b7d] text-white"
                    : pending
                      ? "border-[1.5px] border-[#b17b7d]/55 bg-white/60 text-[#704e52]"
                      : p.aiEvidence
                        ? "border-[1.5px] border-dashed border-ink/30 bg-white/60 text-muted"
                        : "border border-ink/10 bg-white/30 text-faint"
                } ${active ? "outline-4 outline-[#b17b7d]/15" : ""}`}
              >
                {p.lit ? <Check className="size-4" strokeWidth={2.5} /> : i + 1}
              </motion.span>

              <Press
                plain
                ripple={false}
                onClick={() => setOpen(active ? null : p.key)}
                aria-expanded={active}
                className="flex min-h-11 w-full items-center justify-between gap-3 rounded-[16px] px-3 py-1.5 text-left transition-colors hover:bg-white/45"
              >
                <span>
                  <span className={`block text-[14px] ${active ? "font-medium" : ""}`}>
                    {p.name}
                  </span>
                  <span className={`block text-[11.5px] ${status.tone}`}>{status.text}</span>
                </span>
                <ChevronDown
                  className={`size-4 shrink-0 text-faint transition-transform duration-200 ${active ? "rotate-180" : ""}`}
                />
              </Press>

              <AnimatePresence initial={false}>
                {active && (
                  <motion.div
                    initial={{ opacity: 0, height: 0 }}
                    animate={{ opacity: 1, height: "auto" }}
                    exit={{ opacity: 0, height: 0 }}
                    transition={{ type: "tween", duration: 0.22, ease: "easeOut" }}
                    className="overflow-hidden"
                  >
                    <div className="pt-1 pb-2">
                      <p className="px-3 text-[12.5px] leading-relaxed font-light text-muted">
                        {p.desc}
                      </p>
                      {proof ? (
                        <div className="mt-2 rounded-[16px] bg-white/55 p-3">
                          <div className="flex items-center justify-between gap-2">
                            <span
                              className={`rounded-full px-2 py-0.5 text-[10.5px] font-medium ${
                                p.lit
                                  ? "bg-[#b17b7d]/12 text-[#704e52]"
                                  : "bg-ink/[0.06] text-muted"
                              }`}
                            >
                              {p.lit ? "你说过" : "AI 说过"}
                            </span>
                            <Press
                              plain
                              onClick={() => onJump(proof.messageId)}
                              title="定位到原文"
                              className="flex items-center gap-0.5 rounded-full px-2 py-0.5 text-[11.5px] text-muted hover:bg-white/70 hover:text-ink"
                            >
                              原文
                              <ArrowUpRight className="size-3" />
                            </Press>
                          </div>
                          <p className="mt-1.5 line-clamp-3 text-[12.5px] leading-relaxed text-ink/85">
                            {proof.text}
                          </p>
                        </div>
                      ) : (
                        <p className="mt-1.5 px-3 text-[12px] text-faint">这道题还没有涉及到它。</p>
                      )}
                      {!p.lit && p.aiEvidence && (
                        <p className="mt-2 px-3 text-[11.5px] text-l3">
                          试着在回答中用自己的话说出它，就能点亮。
                        </p>
                      )}
                    </div>
                  </motion.div>
                )}
              </AnimatePresence>
              {!last && <div className="h-3" />}
            </li>
          );
        })}
      </ol>
    </section>
  );
}
