"""Validate uploaded files, extract text, and build downloadable replies."""

from __future__ import annotations

import base64
import re
from io import BytesIO
from pathlib import PurePosixPath
from typing import Any

import pypdfium2 as pdfium
from PIL import Image
from pypdf import PdfReader

MAX_FILES = 4
MAX_FILE_BYTES = 8_000_000
MAX_TEXT_CHARS = 40_000
MAX_GATE_CHARS = 6_000
MAX_PDF_PAGES = 6
MIN_PDF_TEXT_CHARS = 80

TEXT_EXTENSIONS = {
    ".txt", ".md", ".py", ".json", ".csv", ".html", ".css", ".js", ".ts",
    ".java", ".c", ".cpp", ".h", ".tex", ".xml", ".yaml", ".yml", ".sql",
    ".r", ".go", ".rs", ".log",
}
PDF_EXTENSIONS = {".pdf"}
ALLOWED_EXTENSIONS = TEXT_EXTENSIONS | PDF_EXTENSIONS

MIME_BY_EXT = {
    ".txt": "text/plain",
    ".md": "text/markdown",
    ".py": "text/x-python",
    ".json": "application/json",
    ".csv": "text/csv",
    ".html": "text/html",
    ".css": "text/css",
    ".js": "text/javascript",
    ".pdf": "application/pdf",
}

LANG_EXT = {
    "python": ".py",
    "py": ".py",
    "javascript": ".js",
    "js": ".js",
    "typescript": ".ts",
    "ts": ".ts",
    "json": ".json",
    "csv": ".csv",
    "markdown": ".md",
    "md": ".md",
    "html": ".html",
    "css": ".css",
    "java": ".java",
    "c": ".c",
    "cpp": ".cpp",
    "sql": ".sql",
    "text": ".txt",
    "txt": ".txt",
}

FILE_GEN_RE = re.compile(
    r"(生成|导出|下载|保存|写成|输出|返回).{0,24}(文件|文档|代码文件)|"
    r"(给我|发我|返回).{0,12}(一个|一份)?.{0,8}(文件|文档)|"
    r"(generate|export|download|save|return).{0,30}(file|document)|"
    r"(文件|file).{0,12}(下载|导出|download)",
    re.IGNORECASE,
)
FENCE_RE = re.compile(r"```([a-zA-Z0-9_+-]*)\n([\s\S]*?)```")


def is_file_generation_request(message: str) -> bool:
    return bool(FILE_GEN_RE.search(message or ""))


def validate_files(files: list[dict[str, Any]] | None) -> list[dict[str, Any]]:
    cleaned: list[dict[str, Any]] = []
    for item in files or []:
        name = _safe_name(str(item.get("name") or "upload.txt"))
        ext = PurePosixPath(name).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise ValueError(f"暂不支持该文件类型：{name}")
        raw = _decode_payload(str(item.get("data") or ""))
        if len(raw) > MAX_FILE_BYTES:
            raise ValueError(f"{name} 超过 8MB，请换一个更小的文件。")
        text = _extract_text(name, raw)
        images: list[str] = []
        if ext in PDF_EXTENSIONS and len(text.strip()) < MIN_PDF_TEXT_CHARS:
            images = _pdf_page_images(name, raw)
        if not text.strip() and not images:
            raise ValueError(f"{name} 没有可读文字，也无法转成页面图片。请改传更清晰的 PDF 或图片。")
        cleaned.append(
            {
                "name": name,
                "mime": MIME_BY_EXT.get(ext, "text/plain"),
                "text": text[:MAX_TEXT_CHARS],
                "images": images,
            }
        )
    if len(cleaned) > MAX_FILES:
        raise ValueError(f"一次最多上传 {MAX_FILES} 个文件。")
    return cleaned


def collect_file_images(files: list[dict[str, Any]] | None) -> list[str]:
    images: list[str] = []
    for item in files or []:
        images.extend(item.get("images") or [])
    return images


def attach_files_to_message(message: str, files: list[dict[str, Any]], *, for_gate: bool = False) -> str:
    text = (message or "").strip()
    if not files:
        return text
    limit = MAX_GATE_CHARS if for_gate else MAX_TEXT_CHARS
    blocks = [text] if text else []
    for item in files:
        body = str(item.get("text") or "")[:limit].strip()
        if body:
            blocks.append(f"[附件 {item['name']}]\n{body}")
        elif item.get("images"):
            blocks.append(
                f"[附件 {item['name']}]\n这份 PDF 没有可提取文字，已转为页面图片，请直接阅读图片中的题目。"
            )
        else:
            blocks.append(f"[附件 {item['name']}]")
    return "\n\n".join(blocks).strip()


def build_returned_files(message: str, reply: str) -> list[dict[str, str]]:
    if not is_file_generation_request(message):
        return []
    files: list[dict[str, str]] = []
    for index, match in enumerate(FENCE_RE.finditer(reply or ""), start=1):
        lang = (match.group(1) or "txt").lower()
        content = match.group(2).strip()
        if not content:
            continue
        ext = LANG_EXT.get(lang, ".txt")
        files.append(_encode_file(f"reply-{index}{ext}", content, MIME_BY_EXT.get(ext, "text/plain")))
    if files:
        return files[:MAX_FILES]
    text = (reply or "").strip()
    if not text:
        return []
    return [_encode_file("reply.md", text, "text/markdown")]


def mock_returned_file(message: str) -> list[dict[str, str]]:
    if not is_file_generation_request(message):
        return []
    content = (
        "# Cognitive Guard 示例文件\n\n"
        f"请求：{message}\n\n"
        "当前是模拟模式。接入 API 后，这里会返回主模型生成的文件。\n"
    )
    return [_encode_file("demo-reply.md", content, "text/markdown")]


def _safe_name(name: str) -> str:
    cleaned = PurePosixPath(name.replace("\\", "/")).name.strip() or "upload.txt"
    return cleaned[:120]


def _decode_payload(data: str) -> bytes:
    value = (data or "").strip()
    if not value:
        raise ValueError("File data is empty.")
    if value.startswith("data:"):
        try:
            _, payload = value.split(",", 1)
        except ValueError as exc:
            raise ValueError("File data URL is invalid.") from exc
        try:
            return base64.b64decode(payload, validate=False)
        except Exception as exc:
            raise ValueError("File data is not valid base64.") from exc
    return value.encode("utf-8")


def _extract_text(name: str, raw: bytes) -> str:
    ext = PurePosixPath(name).suffix.lower()
    if ext in PDF_EXTENSIONS:
        try:
            reader = PdfReader(BytesIO(raw))
            if reader.is_encrypted:
                reader.decrypt("")
            pages = [_extract_pdf_page_text(page) for page in reader.pages]
        except Exception as exc:
            raise ValueError(f"无法读取 PDF：{name}") from exc
        return "\n".join(page for page in pages if page).strip()
    for encoding in ("utf-8", "utf-8-sig", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"{name} 不是可读的文本文件。")


def _extract_pdf_page_text(page: Any) -> str:
    candidates: list[str] = []
    for kwargs in ({}, {"extraction_mode": "layout"}, {"extraction_mode": "plain"}):
        try:
            text = page.extract_text(**kwargs) or ""
        except Exception:
            continue
        cleaned = text.strip()
        if cleaned:
            candidates.append(cleaned)
    return max(candidates, key=len) if candidates else ""


def _pdf_page_images(name: str, raw: bytes) -> list[str]:
    images = _render_pdf_pages(raw)
    if images:
        return images
    return _extract_pdf_embedded_images(raw)


def _render_pdf_pages(raw: bytes) -> list[str]:
    images: list[str] = []
    try:
        document = pdfium.PdfDocument(raw)
    except Exception:
        return []
    try:
        page_count = min(len(document), MAX_PDF_PAGES)
        for index in range(page_count):
            page = document[index]
            bitmap = page.render(scale=1.6)
            pil_image = bitmap.to_pil()
            images.append(_image_to_data_url(pil_image))
    except Exception:
        return images
    finally:
        document.close()
    return images


def _extract_pdf_embedded_images(raw: bytes) -> list[str]:
    images: list[str] = []
    try:
        reader = PdfReader(BytesIO(raw))
        if reader.is_encrypted:
            reader.decrypt("")
        for page in reader.pages:
            for image in page.images:
                try:
                    pil_image = Image.open(BytesIO(image.data))
                    images.append(_image_to_data_url(pil_image))
                except Exception:
                    continue
                if len(images) >= MAX_PDF_PAGES:
                    return images
    except Exception:
        return images
    return images


def _image_to_data_url(image: Image.Image) -> str:
    converted = image.convert("RGB")
    buffer = BytesIO()
    converted.save(buffer, format="JPEG", quality=72)
    payload = base64.b64encode(buffer.getvalue()).decode("ascii")
    return f"data:image/jpeg;base64,{payload}"


def _encode_file(name: str, text: str, mime: str) -> dict[str, str]:
    payload = base64.b64encode(text.encode("utf-8")).decode("ascii")
    return {
        "name": name,
        "mime": mime,
        "data": f"data:{mime};base64,{payload}",
    }
