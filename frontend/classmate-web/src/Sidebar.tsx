import { AnimatePresence, motion } from "motion/react";
import { MessageSquarePlus, PanelLeft, Pin, PinOff, Trash2, Waypoints } from "lucide-react";
import { LEVELS, type Level } from "./gate";
import { LV } from "./levels";
import Press from "./motion";

export interface ConversationSummary {
  id: string;
  title: string;
  updatedAt: number;
  lastLevel: Level | null;
  guiding: boolean;
  empty: boolean;
  pinned?: boolean;
  /** Built-in collaboration map example: can be unpinned but not deleted. */
  showcase?: boolean;
}

const DAY = 86_400_000;

function groupOf(ts: number, now: number) {
  const start = new Date(now).setHours(0, 0, 0, 0);
  if (ts >= start) return "今天";
  if (ts >= start - DAY) return "昨天";
  if (ts >= start - 7 * DAY) return "近 7 天";
  return "更早";
}

function timeOf(ts: number, now: number) {
  const d = new Date(ts);
  return ts >= new Date(now).setHours(0, 0, 0, 0)
    ? d.toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit", hour12: false })
    : `${d.getMonth() + 1}/${d.getDate()}`;
}

/** Left panel: conversation history and the new-chat entry point. */
export default function Sidebar({
  items,
  activeId,
  locked,
  onSelect,
  onNew,
  onDelete,
  onTogglePin,
  onClose,
}: {
  items: ConversationSummary[];
  activeId: string;
  /** True while a reply is generating; switching would misroute it. */
  locked: boolean;
  onSelect: (id: string) => void;
  onNew: () => void;
  onDelete: (id: string) => void;
  onTogglePin: (id: string) => void;
  onClose: () => void;
}) {
  const now = Date.now();
  const sorted = [...items].sort((a, b) => b.updatedAt - a.updatedAt);
  const groups: { name: string; items: ConversationSummary[] }[] = [];
  for (const c of sorted) {
    const name = c.pinned ? "已固定" : groupOf(c.updatedAt, now);
    const g = groups.find((x) => x.name === name);
    if (g) g.items.push(c);
    else groups.push({ name, items: [c] });
  }
  groups.sort((a, b) => Number(b.name === "已固定") - Number(a.name === "已固定"));

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between gap-2 px-5 pt-5">
        <h2 className="text-[17px] font-normal tracking-tight">历史对话</h2>
        <Press
          plain
          ripple={false}
          onClick={onClose}
          aria-label="收起历史对话"
          className="chip flex size-9 items-center justify-center rounded-full text-muted hover:text-ink"
        >
          <PanelLeft className="size-4" />
        </Press>
      </div>

      <div className="px-4 pt-4">
        <Press
          plain
          disabled={locked}
          onClick={onNew}
          className="flex h-10 w-full items-center justify-center gap-2 rounded-full bg-[#b17b7d]/12 text-[13px] font-medium text-[#704e52] ring-1 ring-[#b17b7d]/30 transition-colors hover:bg-[#b17b7d]/18 disabled:opacity-50"
        >
          <MessageSquarePlus className="size-4" />
          新建对话
        </Press>
      </div>

      <nav className="mt-4 min-h-0 flex-1 overflow-y-auto px-3 pb-5" aria-label="历史对话">
        {groups.map((g) => (
          <div key={g.name} className="mb-3">
            <div className="px-2 pb-1.5 text-[11px] text-faint">{g.name}</div>
            <ul className="space-y-0.5">
              <AnimatePresence initial={false}>
                {g.items.map((c) => {
                  const active = c.id === activeId;
                  return (
                    <motion.li
                      key={c.id}
                      layout="position"
                      initial={{ opacity: 0, x: -8 }}
                      animate={{ opacity: 1, x: 0 }}
                      exit={{ opacity: 0, height: 0 }}
                      transition={{ type: "tween", duration: 0.18 }}
                      className="group relative"
                    >
                      <button
                        onClick={() => onSelect(c.id)}
                        disabled={locked && !active}
                        aria-current={active ? "page" : undefined}
                        className={`w-full rounded-[16px] px-3 py-2.5 text-left transition-colors disabled:opacity-50 ${
                          active ? "bg-[#fdfaf7]/75" : "hover:bg-white/40"
                        }`}
                      >
                        <div className="flex items-baseline gap-2 group-focus-within:pr-12 group-hover:pr-12">
                          <span
                            className={`min-w-0 flex-1 truncate text-[13px] ${active ? "text-ink" : "text-ink/80"}`}
                          >
                            {c.title}
                          </span>
                          {/* Status sits where the hover actions appear */}
                          {c.pinned ? (
                            <Pin
                              className="size-3 shrink-0 rotate-45 text-[#b17b7d] group-focus-within:hidden group-hover:hidden"
                              aria-label="已固定"
                            />
                          ) : (
                            <span className="shrink-0 text-[10.5px] text-faint tabular-nums group-focus-within:hidden group-hover:hidden">
                              {timeOf(c.updatedAt, now)}
                            </span>
                          )}
                        </div>
                        <div className="mt-0.5 flex items-center gap-1.5 text-[11px] text-muted">
                          {c.showcase ? (
                            <>
                              <Waypoints className="size-3 text-[#b17b7d]" />
                              点开查看完整协作地图
                            </>
                          ) : c.guiding ? (
                            <>
                              <span className="size-1.5 rounded-full bg-[#b17b7d]" />
                              引导中
                            </>
                          ) : c.lastLevel ? (
                            <>
                              <span className={`size-1.5 rounded-full ${LV[c.lastLevel].bg}`} />
                              {c.lastLevel} · {LEVELS[c.lastLevel].name}
                            </>
                          ) : (
                            "尚未开始"
                          )}
                        </div>
                      </button>
                      {!c.empty && (
                        <div className="absolute top-2 right-2 flex items-center gap-0.5 opacity-0 transition-opacity group-focus-within:opacity-100 group-hover:opacity-100">
                          <button
                            onClick={() => onTogglePin(c.id)}
                            aria-label={c.pinned ? `取消固定：${c.title}` : `固定对话：${c.title}`}
                            title={c.pinned ? "取消固定" : "固定"}
                            className={`flex size-6 items-center justify-center rounded-full hover:bg-white/70 ${
                              c.pinned ? "text-[#b17b7d]" : "text-faint hover:text-[#704e52]"
                            }`}
                          >
                            {c.pinned ? (
                              <PinOff className="size-3.5" />
                            ) : (
                              <Pin className="size-3.5" />
                            )}
                          </button>
                          {
                            <button
                              onClick={() => onDelete(c.id)}
                              disabled={locked}
                              aria-label={`删除对话：${c.title}`}
                              title="删除"
                              className="flex size-6 items-center justify-center rounded-full text-faint hover:bg-white/70 hover:text-l3 disabled:hidden"
                            >
                              <Trash2 className="size-3.5" />
                            </button>
                          }
                        </div>
                      )}
                    </motion.li>
                  );
                })}
              </AnimatePresence>
            </ul>
          </div>
        ))}
      </nav>

      {/* Same x-position as the avatar in the collapsed rail, so it doesn't jump */}
      <div className="flex shrink-0 items-center gap-3 px-4 py-4">
        <UserAvatar />
        <span className="text-[13.5px]">ZH</span>
      </div>
    </div>
  );
}

export function UserAvatar() {
  return (
    <div
      aria-label="当前用户"
      className="flex size-9 shrink-0 items-center justify-center rounded-full bg-[#a98386] text-[12.5px] font-medium tracking-wide text-white"
    >
      ZH
    </div>
  );
}
