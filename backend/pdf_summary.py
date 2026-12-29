"""Detect learning-summary PDF requests and render downloadable PDFs."""

from __future__ import annotations

import base64
import os
import re
import shutil
import subprocess
import tempfile
from datetime import datetime
from io import BytesIO
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

from backend.multimodal import content_to_text

SUMMARY_PDF_RE = re.compile(
    r"(学习)?(对话|聊天)?(总结|摘要|回顾).{0,20}(pdf|PDF)|"
    r"(pdf|PDF).{0,20}(总结|摘要|回顾)|"
    r"(生成|导出|下载|写成|做成).{0,16}(学习)?(对话)?总结|"
    r"(summar(?:y|ise|ize)|export).{0,24}(pdf|conversation|chat)|"
    r"(pdf).{0,16}(summary)",
    re.IGNORECASE,
)

FONT_CANDIDATES = (
    Path(r"C:\Windows\Fonts\msyh.ttc"),
    Path(r"C:\Windows\Fonts\simhei.ttf"),
    Path(r"C:\Windows\Fonts\simsun.ttc"),
    Path("/System/Library/Fonts/PingFang.ttc"),
    Path("/System/Library/Fonts/STHeiti Light.ttc"),
    Path("/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc"),
    Path("/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"),
    Path("/usr/share/fonts/truetype/wqy/wqy-microhei.ttc"),
)

_FONT_NAME = "CognitiveGuardCJK"
_FONT_READY = False


def is_learning_summary_pdf_request(message: str) -> bool:
    return bool(SUMMARY_PDF_RE.search(message or ""))


def history_to_transcript(history: list[dict[str, Any]] | None) -> str:
    lines: list[str] = []
    for item in history or []:
        role = "用户" if item.get("role") == "user" else "助手"
        text = content_to_text(item.get("content")).strip()
        if text:
            lines.append(f"{role}：{text}")
    return "\n\n".join(lines).strip()


def build_summary_prompt(transcript: str) -> str:
    return (
        "请根据下面的学习对话，写一份中文学习总结，供保存为 PDF。\n"
        "只总结已经出现的内容，不要补充对话中没有给出的完整答案或新解法。\n"
        "请按下面结构输出，使用简洁条目：\n"
        "学习主题\n"
        "已讨论要点\n"
        "仍需练习或尚未解决的问题\n"
        "简要回顾\n"
        "公式请写成 $...$ 或 $$...$$，分数写成 \\frac{分子}{分母}，不要把公式拆成普通文字。\n\n"
        f"对话记录：\n{transcript}"
    )


def mock_summary_text(transcript: str) -> str:
    preview = transcript[:800] or "（暂无对话内容）"
    return (
        "学习主题\n当前学习对话\n\n"
        "已讨论要点\n"
        f"{preview}\n\n"
        "仍需练习或尚未解决的问题\n请结合上面的对话继续练习。\n\n"
        "简要回顾\n当前是模拟模式。接入 API 后，这里会由主模型生成正式总结。"
    )


def render_summary_pdf(title: str, body: str) -> bytes:
    rendered = _render_summary_pdf_with_math(title, body)
    if rendered:
        return rendered
    return _render_summary_pdf_text(title, body)


def _render_summary_pdf_text(title: str, body: str) -> bytes:
    _ensure_font()
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=title,
    )
    title_style = ParagraphStyle(
        "SummaryTitle",
        fontName=_FONT_NAME,
        fontSize=18,
        leading=24,
        spaceAfter=8,
    )
    meta_style = ParagraphStyle(
        "SummaryMeta",
        fontName=_FONT_NAME,
        fontSize=10,
        leading=14,
        textColor="#6b5b4b",
        spaceAfter=12,
    )
    heading_style = ParagraphStyle(
        "SummaryHeading",
        fontName=_FONT_NAME,
        fontSize=13,
        leading=18,
        spaceBefore=8,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "SummaryBody",
        fontName=_FONT_NAME,
        fontSize=11,
        leading=16,
        spaceAfter=4,
    )
    story = [
        Paragraph(escape(title), title_style),
        Paragraph(escape(datetime.now().strftime("%Y-%m-%d %H:%M")), meta_style),
    ]
    for raw_line in (body or "").splitlines():
        line = raw_line.strip()
        if not line:
            story.append(Spacer(1, 6))
            continue
        style = heading_style if _is_heading(line) else body_style
        story.append(Paragraph(escape(_plain_math(line)), style))
    document.build(story)
    return buffer.getvalue()


_KATEX_DIR = Path(__file__).resolve().parent.parent / "frontend" / "demo-web" / "vendor" / "katex"
_BROWSER_CANDIDATES = (
    Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Google/Chrome/Application/chrome.exe",
    Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "Google/Chrome/Application/chrome.exe",
    Path(os.environ.get("LOCALAPPDATA", "")) / "Google/Chrome/Application/chrome.exe",
    Path(os.environ.get("PROGRAMFILES", r"C:\Program Files")) / "Microsoft/Edge/Application/msedge.exe",
    Path(os.environ.get("PROGRAMFILES(X86)", r"C:\Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe",
    Path("/usr/bin/google-chrome"),
    Path("/usr/bin/chromium"),
    Path("/usr/bin/chromium-browser"),
    Path("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"),
)
_MATH_SPLIT = re.compile(
    r"\$\$[\s\S]+?\$\$|\\\[[\s\S]+?\\\]|\\\([\s\S]+?\\\)|\$(?:\\\$|[^$\n])+\$"
)


def _render_summary_pdf_with_math(title: str, body: str) -> bytes | None:
    browser = _find_browser()
    css = _KATEX_DIR / "katex.min.css"
    script = _KATEX_DIR / "katex.min.js"
    autorender = _KATEX_DIR / "contrib" / "auto-render.min.js"
    if browser is None or not css.exists() or not script.exists() or not autorender.exists():
        return None
    html = _summary_html(title, body, css, script, autorender)
    try:
        with tempfile.TemporaryDirectory(prefix="cg-summary-") as raw_dir:
            folder = Path(raw_dir)
            html_path = folder / "summary.html"
            pdf_path = folder / "summary.pdf"
            profile = folder / "profile"
            html_path.write_text(html, encoding="utf-8")
            subprocess.run(
                [
                    str(browser),
                    "--headless=new",
                    "--disable-gpu",
                    "--no-first-run",
                    "--no-pdf-header-footer",
                    "--allow-file-access-from-files",
                    f"--user-data-dir={profile}",
                    f"--print-to-pdf={pdf_path}",
                    html_path.as_uri(),
                ],
                check=True,
                timeout=40,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            data = pdf_path.read_bytes()
    except (OSError, subprocess.SubprocessError):
        return None
    return data if data.startswith(b"%PDF") else None


def _find_browser() -> Path | None:
    for path in _BROWSER_CANDIDATES:
        if path and path.exists():
            return path
    for name in ("google-chrome", "chrome", "chromium", "msedge"):
        found = shutil.which(name)
        if found:
            return Path(found)
    return None


def _summary_html(title: str, body: str, css: Path, script: Path, autorender: Path) -> str:
    stamp = escape(datetime.now().strftime("%Y-%m-%d %H:%M"))
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8" />
  <title>{escape(title)}</title>
  <link rel="stylesheet" href="{css.as_uri()}" />
  <style>
    @page {{ size: A4; margin: 18mm 16mm; }}
    body {{
      margin: 0;
      color: #2b241c;
      font-family: "Microsoft YaHei", "PingFang SC", "Noto Sans CJK SC", sans-serif;
      font-size: 12.5px;
      line-height: 1.65;
    }}
    h1 {{ font-size: 24px; margin: 0 0 4px; }}
    .meta {{ color: #6b5b4b; margin: 0 0 18px; }}
    h2 {{ font-size: 16px; margin: 18px 0 8px; }}
    p {{ margin: 0 0 8px; }}
    ul {{ margin: 0 0 8px; padding-left: 1.2em; }}
    li {{ margin: 0 0 4px; }}
    .math-block {{ margin: 8px 0 10px; text-align: center; }}
    .katex-display {{ margin: 0.4em 0; }}
  </style>
</head>
<body>
  <h1>{escape(title)}</h1>
  <p class="meta">{stamp}</p>
  {_body_to_html(body)}
  <script src="{script.as_uri()}"></script>
  <script src="{autorender.as_uri()}"></script>
  <script>
    renderMathInElement(document.body, {{
      delimiters: [
        {{ left: "$$", right: "$$", display: true }},
        {{ left: "\\\\[", right: "\\\\]", display: true }},
        {{ left: "$", right: "$", display: false }},
        {{ left: "\\\\(", right: "\\\\)", display: false }}
      ],
      throwOnError: false
    }});
  </script>
</body>
</html>
"""


def _body_to_html(body: str) -> str:
    blocks: list[str] = []

    def stash(match: re.Match[str]) -> str:
        blocks.append(match.group(0))
        return f"@@MATH{len(blocks) - 1}@@"

    protected = _MATH_SPLIT.sub(stash, body or "")
    parts: list[str] = []
    list_open = False
    for raw_line in protected.splitlines():
        line = raw_line.strip()
        if not line:
            if list_open:
                parts.append("</ul>")
                list_open = False
            continue
        if _is_heading(line):
            if list_open:
                parts.append("</ul>")
                list_open = False
            parts.append(f"<h2>{_restore_math(escape(line.lstrip('#').strip()), blocks)}</h2>")
            continue
        if re.fullmatch(r"@@MATH\d+@@", line):
            if list_open:
                parts.append("</ul>")
                list_open = False
            parts.append(f'<div class="math-block">{_restore_math(line, blocks)}</div>')
            continue
        item = line[1:].strip() if line.startswith(("-", "•", "*")) else ""
        if item:
            if not list_open:
                parts.append("<ul>")
                list_open = True
            parts.append(f"<li>{_restore_math(escape(item), blocks)}</li>")
            continue
        if list_open:
            parts.append("</ul>")
            list_open = False
        parts.append(f"<p>{_restore_math(escape(line), blocks)}</p>")
    if list_open:
        parts.append("</ul>")
    return "\n".join(parts)


def _restore_math(text: str, blocks: list[str]) -> str:
    for index, block in enumerate(blocks):
        text = text.replace(f"@@MATH{index}@@", escape(block))
    return text


def _plain_math(line: str) -> str:
    text = line
    text = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"(\1)/(\2)", text)
    replacements = {
        r"\boxplus": "⊞",
        r"\square": "□",
        r"\boxed": "",
        r"\left": "",
        r"\right": "",
        r"\[": "",
        r"\]": "",
        r"\(": "",
        r"\)": "",
        "$$": "",
    }
    for source, target in replacements.items():
        text = text.replace(source, target)
    return text.replace("{", "").replace("}", "")


def encode_pdf_file(name: str, pdf_bytes: bytes) -> dict[str, str]:
    payload = base64.b64encode(pdf_bytes).decode("ascii")
    return {
        "name": name,
        "mime": "application/pdf",
        "data": f"data:application/pdf;base64,{payload}",
    }


def _is_heading(line: str) -> bool:
    headings = {
        "学习主题",
        "已讨论要点",
        "仍需练习或尚未解决的问题",
        "简要回顾",
    }
    cleaned = line.lstrip("#").strip().rstrip("：:")
    return cleaned in headings or line.startswith("#")


def _ensure_font() -> None:
    global _FONT_READY
    if _FONT_READY:
        return
    for path in FONT_CANDIDATES:
        if not path.exists():
            continue
        try:
            if path.suffix.lower() == ".ttc":
                pdfmetrics.registerFont(TTFont(_FONT_NAME, str(path), subfontIndex=0))
            else:
                pdfmetrics.registerFont(TTFont(_FONT_NAME, str(path)))
            _FONT_READY = True
            return
        except Exception:
            continue
    raise RuntimeError("No Chinese font is available for PDF summary generation.")
