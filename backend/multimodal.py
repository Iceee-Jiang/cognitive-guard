"""Helpers for text, image input, and image generation."""

from __future__ import annotations

import re
from typing import Any

MAX_IMAGES = 4
MAX_IMAGE_CHARS = 6_000_000
IMAGE_GEN_RE = re.compile(
    r"(生成|画|绘制|做).{0,24}(图片|图像|插图|照片)|"
    r"(generate|create|draw|make).{0,40}(image|picture|illustration|photo)",
    re.IGNORECASE,
)


def content_to_text(content: Any) -> str:
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
                continue
            if not isinstance(item, dict):
                continue
            if item.get("type") == "text":
                parts.append(str(item.get("text") or ""))
            elif item.get("type") in {"image_url", "image"}:
                parts.append("[图片]")
        return "\n".join(part for part in parts if part).strip()
    return str(content)


def extract_images(content: Any) -> list[str]:
    urls: list[str] = []
    if not isinstance(content, list):
        return urls
    for item in content:
        if not isinstance(item, dict):
            continue
        if item.get("type") == "image_url":
            image = item.get("image_url") or {}
            url = image.get("url") if isinstance(image, dict) else image
            if url:
                urls.append(str(url))
        elif item.get("type") == "image" and item.get("url"):
            urls.append(str(item["url"]))
    return urls


def validate_images(images: list[str] | None) -> list[str]:
    cleaned: list[str] = []
    for image in images or []:
        value = (image or "").strip()
        if not value:
            continue
        if not (
            value.startswith("data:image/")
            or value.startswith("https://")
            or value.startswith("http://")
        ):
            raise ValueError("Images must be data URLs or http(s) links.")
        if len(value) > MAX_IMAGE_CHARS:
            raise ValueError("One image is too large.")
        cleaned.append(value)
    if len(cleaned) > MAX_IMAGES:
        raise ValueError(f"At most {MAX_IMAGES} images are allowed.")
    return cleaned


def build_user_content(message: str, images: list[str] | None = None) -> str | list[dict[str, Any]]:
    text = (message or "").strip()
    image_list = images or []
    if not image_list:
        return text
    parts: list[dict[str, Any]] = []
    parts.append({"type": "text", "text": text or "请看这张图片。"})
    for url in image_list:
        parts.append({"type": "image_url", "image_url": {"url": url}})
    return parts


def message_to_markdown(message: dict[str, Any]) -> str:
    chunks: list[str] = []
    content = message.get("content")
    if isinstance(content, str) and content.strip():
        chunks.append(content)
    elif isinstance(content, list):
        for item in content:
            if not isinstance(item, dict):
                continue
            if item.get("type") == "text" and item.get("text"):
                chunks.append(str(item["text"]))
            elif item.get("type") in {"image_url", "output_image", "image"}:
                url = _part_image_url(item)
                if url:
                    chunks.append(f"![image]({url})")
    for image in message.get("images") or []:
        url = image.get("image_url", {}).get("url") if isinstance(image, dict) else image
        if isinstance(image, dict) and not url:
            url = image.get("url")
        if url:
            chunks.append(f"![image]({url})")
    return "\n\n".join(chunks).strip()


def is_image_generation_request(message: str) -> bool:
    return bool(IMAGE_GEN_RE.search(message or ""))


def _part_image_url(item: dict[str, Any]) -> str:
    if item.get("url"):
        return str(item["url"])
    image = item.get("image_url")
    if isinstance(image, dict):
        return str(image.get("url") or "")
    if isinstance(image, str):
        return image
    b64 = item.get("b64_json") or item.get("image_base64")
    if b64:
        return f"data:image/png;base64,{b64}"
    return ""
