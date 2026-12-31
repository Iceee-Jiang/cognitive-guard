import { useEffect, useLayoutEffect, useRef, useState } from "react";
import { createPortal } from "react-dom";
import { AnimatePresence, motion } from "motion/react";
import { FileDown } from "lucide-react";
import Press from "./motion";
import type { ExportScope } from "./exportPdf";

const OPTIONS: { value: ExportScope; label: string; desc: string; needsMap?: boolean }[] = [
  {
    value: "all",
    label: "会话与协作地图",
    desc: "完整对话，后附每个任务的协作地图",
    needsMap: true,
  },
  { value: "chat", label: "仅会话", desc: "只导出问答记录" },
  { value: "map", label: "仅协作地图", desc: "认知贡献与知识点掌握情况", needsMap: true },
];

/** Header button with a popover to pick what the conversation PDF should contain. */
export default function ExportMenu({
  disabled,
  hasMap,
  onExport,
}: {
  disabled: boolean;
  hasMap: boolean;
  onExport: (scope: ExportScope) => Promise<void>;
}) {
  const [open, setOpen] = useState(false);
  const [scope, setScope] = useState<ExportScope>("all");
  const [busy, setBusy] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const popRef = useRef<HTMLDivElement>(null);
  const [pos, setPos] = useState<{ top: number; right: number } | null>(null);

  // The popover is portalled to <body> so no sibling stacking context can cover it;
  // anchor it under the button and keep it there on resize.
  useLayoutEffect(() => {
    if (!open) return;
    const place = () => {
      const r = ref.current?.getBoundingClientRect();
      if (r) setPos({ top: r.bottom + 8, right: Math.max(12, window.innerWidth - r.right) });
    };
    place();
    window.addEventListener("resize", place);
    return () => window.removeEventListener("resize", place);
  }, [open]);

  // Without a map, fall back to the only meaningful choice.
  const chosen = !hasMap && scope !== "chat" ? "chat" : scope;

  useEffect(() => {
    if (!open) return;
    const onDown = (e: PointerEvent) => {
      const t = e.target as Node;
      if (!ref.current?.contains(t) && !popRef.current?.contains(t)) setOpen(false);
    };
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    document.addEventListener("pointerdown", onDown);
    document.addEventListener("keydown", onKey);
    return () => {
      document.removeEventListener("pointerdown", onDown);
      document.removeEventListener("keydown", onKey);
    };
  }, [open]);

  const run = async () => {
    setBusy(true);
    try {
      await onExport(chosen);
      setOpen(false);
    } catch (err) {
      console.error("PDF export failed", err);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div ref={ref} className="relative">
      <Press
        plain
        ripple={false}
        onClick={() => setOpen((o) => !o)}
        disabled={disabled}
        aria-expanded={open}
        aria-haspopup="dialog"
        title="导出 PDF"
        className={`flex h-9 items-center gap-1.5 rounded-[12px] px-3 text-[12.5px] ring-1 transition-colors duration-200 disabled:opacity-40 ${
          open
            ? "bg-[#b17b7d]/12 text-[#704e52] ring-[#b17b7d]/35"
            : "glass text-muted ring-transparent hover:text-ink"
        }`}
      >
        <FileDown className="size-4" />
        <span className="hidden sm:inline">导出</span>
      </Press>

      {createPortal(
        <AnimatePresence>
          {open && pos && (
            <motion.div
              ref={popRef}
              role="dialog"
              aria-label="导出 PDF"
              initial={{ opacity: 0, y: -6, scale: 0.97 }}
              animate={{ opacity: 1, y: 0, scale: 1 }}
              exit={{ opacity: 0, y: -6, scale: 0.97 }}
              transition={{ type: "tween", duration: 0.18, ease: "easeOut" }}
              style={{ originX: 1, originY: 0, top: pos.top, right: pos.right }}
              className="glass fixed z-[100] w-[300px] max-w-[calc(100vw-24px)] rounded-[20px] p-3"
            >
              <div className="px-2 pt-1 pb-2 text-[13.5px] font-medium">导出为 PDF</div>
              <div role="radiogroup" className="space-y-1">
                {OPTIONS.map((o) => {
                  const off = o.needsMap && !hasMap;
                  const on = chosen === o.value;
                  return (
                    <button
                      key={o.value}
                      role="radio"
                      aria-checked={on}
                      disabled={off}
                      onClick={() => setScope(o.value)}
                      className={`flex w-full items-start gap-3 rounded-[16px] px-3 py-2.5 text-left transition-colors disabled:opacity-40 ${
                        on ? "bg-[#fdfaf7]/80" : "hover:bg-white/40"
                      }`}
                    >
                      <span
                        className={`mt-0.5 flex size-4 shrink-0 items-center justify-center rounded-full border-[1.5px] transition-colors ${
                          on ? "border-[#b17b7d]" : "border-ink/25"
                        }`}
                      >
                        {on && <span className="size-2 rounded-full bg-[#b17b7d]" />}
                      </span>
                      <span>
                        <span className="block text-[13px]">{o.label}</span>
                        <span className="block text-[11.5px] text-muted">
                          {off ? "这段会话还没有协作地图" : o.desc}
                        </span>
                      </span>
                    </button>
                  );
                })}
              </div>
              <Press
                plain
                onClick={run}
                disabled={busy}
                className="mt-3 flex h-10 w-full items-center justify-center gap-2 rounded-[14px] bg-[#b17b7d] text-[13px] font-medium text-white transition-colors hover:bg-[#9c6a6c] disabled:opacity-60"
              >
                <FileDown className={`size-4 ${busy ? "animate-pulse" : ""}`} />
                {busy ? "导出中…" : "下载 PDF"}
              </Press>
            </motion.div>
          )}
        </AnimatePresence>,
        document.body,
      )}
    </div>
  );
}
