"""Validate uploaded files, extract text, and build downloadable replies."""

from __future__ import annotations

import base64
import re
from io import BytesIO
from pathlib import PurePosixPath
from typing import Any

from pypdf import PdfReader

MAX_FILES = 4
MAX_FILE_BYTES = 1_500_000
MAX_TEXT_CHARS = 40_000
MAX_GATE_CHARS = 6_000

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


def validate_files(files: list[dict[str, Any]] | None) -> list[dict[str, str]]:
    cleaned: list[dict[str, str]] = []
    for item in files or []:
        name = _safe_name(str(item.get("name") or "upload.txt"))
        ext = PurePosixPath(name).suffix.lower()
        if ext not in ALLOWED_EXTENSIONS:
            raise ValueError(f"Unsupported file type: {name}")
        raw = _decode_payload(str(item.get("data") or ""))
        if len(raw) > MAX_FILE_BYTES:
            raise ValueError(f"{name} is too large.")
        text = _extract_text(name, raw)
        if not text.strip():
            raise ValueError(f"{name} has no readable text.")
        cleaned.append(
            {
                "name": name,
                "mime": MIME_BY_EXT.get(ext, "text/plain"),
                "text": text[:MAX_TEXT_CHARS],
            }
        )
    if len(cleaned) > MAX_FILES:
        raise ValueError(f"At most {MAX_FILES} files are allowed.")
    return cleaned


def attach_files_to_message(message: str, files: list[dict[str, str]], *, for_gate: bool = False) -> str:
    text = (message or "").strip()
    if not files:
        return text
    limit = MAX_GATE_CHARS if for_gate else MAX_TEXT_CHARS
    blocks = [text] if text else []
    for item in files:
        body = item["text"][:limit]
        blocks.append(f"[附件 {item['name']}]\n{body}")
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
            pages = [(page.extract_text() or "") for page in reader.pages]
        except Exception as exc:
            raise ValueError(f"Could not read PDF: {name}") from exc
        return "\n".join(pages).strip()
    for encoding in ("utf-8", "utf-8-sig", "gb18030"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"{name} is not a readable text file.")


def _encode_file(name: str, text: str, mime: str) -> dict[str, str]:
    payload = base64.b64encode(text.encode("utf-8")).decode("ascii")
    return {
        "name": name,
        "mime": mime,
        "data": f"data:{mime};base64,{payload}",
    }
