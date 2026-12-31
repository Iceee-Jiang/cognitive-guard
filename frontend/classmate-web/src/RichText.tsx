import { useEffect, useRef } from "react";
import DOMPurify from "dompurify";
import { marked } from "marked";
import renderMathInElement from "katex/contrib/auto-render";

const MATH_DELIMITERS = [
  { left: "$$", right: "$$", display: true },
  { left: "\\[", right: "\\]", display: true },
  { left: "$", right: "$", display: false },
  { left: "\\(", right: "\\)", display: false },
];

function escapeHtml(text: string) {
  return text
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function renderRichText(text: string) {
  const blocks: string[] = [];
  const protectedText = (text || "").replace(
    /\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\\([\s\S]+?\\\)|\$(?:\\\$|[^$\n])+\$/g,
    (match) => {
      const token = `@@MATH${blocks.length}@@`;
      blocks.push(match);
      return token;
    },
  );
  const rawHtml = marked.parse(protectedText, { breaks: true, async: false }) as string;
  const restored = blocks.reduce(
    (current, block, index) => current.replaceAll(`@@MATH${index}@@`, escapeHtml(block)),
    rawHtml,
  );
  return DOMPurify.sanitize(restored);
}

export default function RichText({ text }: { text: string }) {
  const ref = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!ref.current) return;
    renderMathInElement(ref.current, {
      delimiters: MATH_DELIMITERS,
      throwOnError: false,
    });
  }, [text]);

  return (
    <div
      ref={ref}
      className="rich-text text-[15px] leading-[1.75]"
      dangerouslySetInnerHTML={{ __html: renderRichText(text) }}
    />
  );
}
