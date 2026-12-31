const esc = (s: string) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;");

const isCode = (line: string) => /^(SELECT|FROM|WHERE|GROUP|HAVING|ORDER)\b/.test(line);

/** Render reply lines, merging consecutive SQL lines into one code block. */
function body(reply: string) {
  const out: string[] = [];
  let code: string[] = [];
  const flush = () => {
    if (code.length) out.push(`<pre>${code.map(esc).join("\n")}</pre>`);
    code = [];
  };
  for (const line of reply.split("\n")) {
    if (isCode(line)) {
      code.push(line);
      continue;
    }
    flush();
    out.push(line.trim() ? `<p>${esc(line)}</p>` : "");
  }
  flush();
  return out.join("");
}

const STYLE = `
  * { box-sizing: border-box; }
  html, body { background: #fff; }
  body { margin: 0; width: 794px; padding: 40px 64px; color: #3b2f31; font: 14px/1.8 Helvetica, "Helvetica Neue", "PingFang SC", "Hiragino Sans GB", "Microsoft YaHei", Arial, sans-serif; }
  header { display: flex; justify-content: space-between; align-items: baseline; border-bottom: 1px solid #e6d9d4; padding-bottom: 10px; margin-bottom: 22px; }
  .brand { font-size: 18px; letter-spacing: -0.01em; }
  .meta { font-size: 11px; color: #8a7c7e; }
  h1 { font-size: 20px; font-weight: 400; margin: 0 0 18px; line-height: 1.5; }
  h2 { font-size: 16px; font-weight: 500; margin: 28px 0 12px; padding-top: 14px; border-top: 1px solid #efe5e1; }
  h2:first-of-type { border-top: 0; padding-top: 0; margin-top: 6px; }
  h3 { font-size: 14px; font-weight: 500; margin: 18px 0 8px; }
  .label { font-size: 11px; color: #8a7c7e; letter-spacing: 0.08em; margin: 0 0 6px; }
  .question { background: #f9efe8; border-radius: 12px; padding: 12px 16px; margin-bottom: 22px; }
  .level { display: inline-block; font-size: 11px; color: #704e52; background: #f3e6e3; border-radius: 99px; padding: 2px 10px; margin-bottom: 8px; }
  p { margin: 0 0 6px; }
  pre { font: 12.5px/1.7 "JetBrains Mono", ui-monospace, Menlo, monospace; background: #f4f1f2; border-radius: 10px; padding: 10px 14px; margin: 8px 0 12px; white-space: pre-wrap; }
  .checkpoint { margin-top: 12px; border-left: 3px solid #b17b7d; padding: 4px 0 4px 14px; }
  .msg { margin: 0 0 16px; }
  .who { font-size: 11px; color: #8a7c7e; margin-bottom: 4px; }
  .user { background: #f9efe8; border-radius: 12px; padding: 10px 16px; margin-left: 80px; white-space: pre-wrap; }
  .ai { border: 1px solid #eee3df; border-radius: 12px; padding: 12px 16px; }
  .score { display: flex; align-items: baseline; gap: 16px; background: #faf5f2; border-radius: 12px; padding: 14px 18px; }
  .pct { font-size: 34px; font-weight: 300; line-height: 1; }
  .legend { font-size: 12px; color: #6f6264; }
  .legend span { margin-right: 14px; }
  .dot { display: inline-block; width: 8px; height: 8px; border-radius: 99px; margin-right: 5px; vertical-align: 1px; }
  .kp { display: flex; gap: 12px; padding: 8px 0; border-bottom: 1px dashed #eadfdb; }
  .kp:last-child { border-bottom: 0; }
  .node { flex: none; width: 22px; height: 22px; border-radius: 99px; font-size: 11px; line-height: 22px; text-align: center; margin-top: 2px; }
  .node.lit { background: #b17b7d; color: #fff; }
  .node.ai { border: 1.5px dashed #b3a9ab; color: #8a7c7e; line-height: 19px; }
  .node.none { border: 1px solid #e5dcdc; color: #b3a9ab; line-height: 20px; }
  .kp-name { font-size: 13.5px; }
  .kp-status { font-size: 11px; margin-left: 8px; }
  .kp-proof { font-size: 12px; color: #6f6264; margin-top: 2px; }
`;

// Blocks a page break shouldn't cut through.
const BLOCKS = "header, h1, h2, h3, p, pre, .question, .msg, .score, .kp, .checkpoint";

function shell(inner: string) {
  const date = new Date().toLocaleString("zh-CN", { hour12: false });
  return `<!doctype html><html lang="zh-CN"><head><meta charset="utf-8" /><style>${STYLE}</style></head><body>
<header><span class="brand">Cognitive Guard</span><span class="meta">${esc(date)}</span></header>
${inner}
</body></html>`;
}

const stamp = () => {
  const d = new Date();
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}-${pad(d.getHours())}${pad(d.getMinutes())}`;
};

/**
 * Lay out HTML in an isolated frame, rasterise it, and page it into a downloaded A4 PDF.
 * Rasterising keeps Chinese text rendered by system fonts without embedding a CJK font.
 */
async function renderPdf(html: string, filename: string) {
  // Isolated frame: keeps the app's stylesheet (and its modern color syntax) out of the render.
  const frame = document.createElement("iframe");
  frame.setAttribute("aria-hidden", "true");
  frame.style.cssText =
    "position:fixed;left:-10000px;top:0;width:794px;height:1123px;border:0;visibility:hidden;";
  document.body.appendChild(frame);
  try {
    const doc = frame.contentDocument!;
    doc.open();
    doc.write(html);
    doc.close();
    await doc.fonts?.ready;

    const [{ jsPDF }, { default: html2canvas }] = await Promise.all([
      import("jspdf"),
      import("html2canvas-pro"),
    ]);
    const scale = 2;
    const canvas = await html2canvas(doc.body, {
      scale,
      backgroundColor: "#ffffff",
      width: 794,
      windowWidth: 794,
    });

    // Candidate break points: bottoms of blocks, in canvas pixels.
    const top = doc.body.getBoundingClientRect().top;
    const breaks = [...doc.querySelectorAll(BLOCKS)]
      .map((el) => Math.round((el.getBoundingClientRect().bottom - top) * scale))
      .sort((a, b) => a - b);

    const pdf = new jsPDF({ unit: "mm", format: "a4" });
    const pageW = 210;
    const margin = 14; // vertical page margin; horizontal space is baked into the layout
    const pxPerMm = canvas.width / pageW;
    const maxH = Math.floor((297 - margin * 2) * pxPerMm);

    let y = 0;
    for (let page = 0; y < canvas.height; page++) {
      let end = Math.min(y + maxH, canvas.height);
      if (end < canvas.height) {
        // Break after the last block that fits, unless that wastes more than half the page.
        const fit = breaks.filter((b) => b > y && b <= end).pop();
        if (fit && fit - y > maxH / 2) end = fit + 8 * scale;
      }
      const h = end - y;
      const slice = document.createElement("canvas");
      slice.width = canvas.width;
      slice.height = h;
      slice.getContext("2d")!.drawImage(canvas, 0, y, canvas.width, h, 0, 0, canvas.width, h);
      if (page) pdf.addPage();
      pdf.addImage(slice.toDataURL("image/jpeg", 0.92), "JPEG", 0, margin, pageW, h / pxPerMm);
      y = end;
    }

    pdf.save(filename);
  } finally {
    frame.remove();
  }
}

/* ------------------------------------------------------------------ */

export async function exportReplyPdf(opts: {
  question?: string;
  reply: string;
  level: string;
  checkpoint?: string;
}) {
  const inner = `
${opts.question ? `<p class="label">问题</p><div class="question">${esc(opts.question)}</div>` : ""}
<p class="label">回答</p>
<span class="level">${esc(opts.level)}</span>
${body(opts.reply)}
${opts.checkpoint ? `<div class="checkpoint"><p class="label">检查点</p><p>${esc(opts.checkpoint)}</p></div>` : ""}`;
  await renderPdf(shell(inner), `Cognitive-Guard-回答-${stamp()}.pdf`);
}

export type ExportScope = "all" | "chat" | "map";

export interface ExportMessage {
  role: "user" | "assistant";
  text: string;
  level?: string;
  checkpoint?: string;
}

export interface ExportTask {
  index: number;
  title: string;
  status: string;
  /** Learner share 0..100, or null before any stage settles. */
  share: number | null;
  breakdown: { label: string; count: number; color: string }[];
  summary: string;
  knowledge: { name: string; state: "lit" | "ai" | "none"; proof?: string }[];
}

const KP_STATE = {
  lit: { text: "已点亮", color: "#704e52" },
  ai: { text: "仅 AI 提到", color: "#a35d5d" },
  none: { text: "尚未涉及", color: "#b3a9ab" },
};

function chatHtml(messages: ExportMessage[]) {
  return messages
    .map((m) =>
      m.role === "user"
        ? `<div class="msg"><div class="who" style="text-align:right">你</div><div class="user">${esc(m.text)}</div></div>`
        : `<div class="msg"><div class="who">Cognitive Guard</div><div class="ai">
${m.level ? `<span class="level">${esc(m.level)}</span>` : ""}
${body(m.text)}
${m.checkpoint ? `<div class="checkpoint"><p class="label">检查点</p><p>${esc(m.checkpoint)}</p></div>` : ""}
</div></div>`,
    )
    .join("");
}

function mapHtml(tasks: ExportTask[]) {
  if (!tasks.length)
    return `<p style="color:#8a7c7e">这段会话还没有需要引导的任务，暂无协作地图。</p>`;
  return tasks
    .map((t) => {
      const lit = t.knowledge.filter((k) => k.state === "lit").length;
      return `
<h3>任务 ${t.index} · ${esc(t.status)}</h3>
<p style="color:#6f6264">${esc(t.title)}</p>
<div class="score">
  <div><div class="label">你的认知贡献</div><span class="pct">${t.share ?? "–"}</span>${t.share != null ? "%" : ""}</div>
  <div class="legend">${t.breakdown
    .filter((b) => b.count)
    .map(
      (b) =>
        `<span><i class="dot" style="background:${b.color}"></i>${esc(b.label)} ${b.count} 项</span>`,
    )
    .join("")}</div>
</div>
<p style="margin-top:10px">${esc(t.summary)}</p>
<p class="label" style="margin-top:16px">知识点掌握 · 已点亮 ${lit} / ${t.knowledge.length}</p>
${t.knowledge
  .map(
    (
      k,
      i,
    ) => `<div class="kp"><div class="node ${k.state}">${k.state === "lit" ? "✓" : i + 1}</div><div>
<span class="kp-name">${esc(k.name)}</span><span class="kp-status" style="color:${KP_STATE[k.state].color}">${KP_STATE[k.state].text}</span>
${k.proof ? `<div class="kp-proof">${k.state === "lit" ? "你说过" : "AI 说过"}：${esc(k.proof.length > 80 ? `${k.proof.slice(0, 80)}…` : k.proof)}</div>` : ""}
</div></div>`,
  )
  .join("")}`;
    })
    .join("");
}

export async function exportConversationPdf(opts: {
  title: string;
  scope: ExportScope;
  messages: ExportMessage[];
  tasks: ExportTask[];
}) {
  const parts = [`<h1>${esc(opts.title)}</h1>`];
  if (opts.scope !== "map") parts.push(`<h2>会话记录</h2>${chatHtml(opts.messages)}`);
  if (opts.scope !== "chat") parts.push(`<h2>协作地图</h2>${mapHtml(opts.tasks)}`);
  const kind = { all: "会话与协作地图", chat: "会话", map: "协作地图" }[opts.scope];
  await renderPdf(shell(parts.join("")), `Cognitive-Guard-${kind}-${stamp()}.pdf`);
}
