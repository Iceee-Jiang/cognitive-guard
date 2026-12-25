"""Detect learning-summary PDF requests and render downloadable PDFs."""

from __future__ import annotations

import base64
import re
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
        "简要回顾\n\n"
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
        story.append(Paragraph(escape(line), style))
    document.build(story)
    return buffer.getvalue()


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
