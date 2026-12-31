import { useEffect, useRef, useState, type RefObject } from "react";
import { AnimatePresence, motion } from "motion/react";

export interface OutlineItem {
  id: string;
  text: string;
}

/**
 * Floating conversation outline: one tick per user question along the chat's right edge.
 * Hovering expands it into a list; clicking scrolls to that question.
 */
export default function ChatOutline({
  items,
  scrollRef,
  onJump,
  onCurrent,
}: {
  items: OutlineItem[];
  scrollRef: RefObject<HTMLDivElement | null>;
  onJump: (id: string) => void;
  /** Reports the question currently in view as the user scrolls. */
  onCurrent?: (id: string | null) => void;
}) {
  const [open, setOpen] = useState(false);
  const [current, setCurrent] = useState<string | null>(null);
  // Short grace period so a slightly off-course pointer doesn't collapse the list.
  const closeTimer = useRef<number | undefined>(undefined);
  const show = () => {
    window.clearTimeout(closeTimer.current);
    setOpen(true);
  };
  const hide = () => {
    window.clearTimeout(closeTimer.current);
    closeTimer.current = window.setTimeout(() => setOpen(false), 220);
  };
  useEffect(() => () => window.clearTimeout(closeTimer.current), []);

  const lock = useRef<string | null>(null);
  const settle = useRef<number | undefined>(undefined);
  useEffect(() => () => window.clearTimeout(settle.current), []);
  const jump = (id: string) => {
    lock.current = id;
    setCurrent(id);
    onJump(id);
    // If the target is already in place no scroll fires; release the lock anyway.
    window.clearTimeout(settle.current);
    settle.current = window.setTimeout(() => (lock.current = null), 900);
  };

  const onCurrentRef = useRef(onCurrent);
  onCurrentRef.current = onCurrent;
  useEffect(() => onCurrentRef.current?.(current), [current]);

  // Track the last question whose bubble has scrolled past the upper third of the viewport.
  useEffect(() => {
    const el = scrollRef.current;
    if (!el) return;
    const update = () => {
      // While a click-jump scrolls, keep the target highlighted; re-sync once scrolling settles.
      if (lock.current) {
        window.clearTimeout(settle.current);
        settle.current = window.setTimeout(() => {
          lock.current = null;
          update();
        }, 160);
        return;
      }
      const line = el.getBoundingClientRect().top + el.clientHeight / 3;
      let hit = items[0]?.id ?? null;
      for (const it of items) {
        const node = document.getElementById(`msg-${it.id}`);
        if (node && node.getBoundingClientRect().top <= line) hit = it.id;
      }
      // At the very bottom the last question is the one in view.
      if (el.scrollTop + el.clientHeight >= el.scrollHeight - 4) hit = items.at(-1)?.id ?? hit;
      setCurrent(hit);
    };
    update();
    el.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update);
    return () => {
      el.removeEventListener("scroll", update);
      window.removeEventListener("resize", update);
    };
  }, [items, scrollRef]);

  if (items.length < 2) return null;

  return (
    <nav
      aria-label="会话目录"
      // Geometry is mirrored by the chat column's md:pr-16 gutter in App; keep them in sync.
      className="absolute top-1/2 right-3 z-20 hidden -translate-y-1/2 md:block"
      onMouseEnter={show}
      onMouseLeave={hide}
      onFocus={show}
      onBlur={(e) => !e.currentTarget.contains(e.relatedTarget as Node) && hide()}
    >
      <div className="relative flex items-center">
        <AnimatePresence>
          {open && (
            <motion.div
              initial={{ opacity: 0, x: 8, scale: 0.97 }}
              animate={{ opacity: 1, x: 0, scale: 1 }}
              exit={{ opacity: 0, x: 8, scale: 0.97 }}
              transition={{ type: "tween", duration: 0.18, ease: "easeOut" }}
              style={{ originX: 1 }}
              // pr-2 is a transparent bridge to the rail, so the pointer never leaves the hover area
              className="absolute top-1/2 right-full w-[268px] -translate-y-1/2 pr-2"
            >
              <div className="glass rounded-[20px] p-2">
                <div className="px-2.5 pt-1 pb-1.5 text-[11.5px] text-muted">会话目录</div>
                <ol className="max-h-[56vh] space-y-0.5 overflow-y-auto">
                  {items.map((it, i) => {
                    const on = it.id === current;
                    return (
                      <li key={it.id}>
                        <button
                          onClick={() => jump(it.id)}
                          className={`relative flex w-full items-baseline gap-2 rounded-[14px] px-2.5 py-2 text-left text-[12.5px] transition-colors duration-300 ${
                            on ? "text-[#704e52]" : "text-ink/75 hover:bg-white/30"
                          }`}
                        >
                          {on && (
                            // One highlight that glides between rows instead of blinking
                            <motion.span
                              layoutId="outline-active"
                              aria-hidden
                              className="absolute inset-0 rounded-[14px] bg-white/70"
                              transition={{
                                type: "tween",
                                duration: 0.32,
                                ease: [0.22, 1, 0.36, 1],
                              }}
                            />
                          )}
                          <span className="relative w-4 shrink-0 text-[10.5px] text-faint tabular-nums">
                            {i + 1}
                          </span>
                          <span className="relative line-clamp-2 min-w-0 flex-1">
                            {it.text || "（附件）"}
                          </span>
                        </button>
                      </li>
                    );
                  })}
                </ol>
              </div>
            </motion.div>
          )}
        </AnimatePresence>

        {/* Bare ticks on the ground; the padding is a transparent hover target */}
        <div className="flex max-h-[56vh] flex-col items-end gap-2 overflow-hidden px-2 py-3">
          {items.map((it) => {
            const on = it.id === current;
            return (
              <button
                key={it.id}
                onClick={() => jump(it.id)}
                aria-label={it.text.slice(0, 40) || "附件消息"}
                className="flex h-2 items-center"
              >
                <span
                  className={`block h-[2px] rounded-full transition-[width,background-color] duration-300 ease-[cubic-bezier(0.22,1,0.36,1)] ${
                    on ? "w-4 bg-[#b17b7d]" : "w-2.5 bg-ink/25"
                  }`}
                />
              </button>
            );
          })}
        </div>
      </div>
    </nav>
  );
}
