"""File upload, extraction, and downloadable reply tests."""

from __future__ import annotations

import base64
import unittest
from unittest.mock import patch

from io import BytesIO

from PIL import Image, ImageDraw
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

from backend.files import (
    attach_files_to_message,
    build_returned_files,
    is_file_generation_request,
    validate_files,
)
from backend.pdf_summary import (
    history_to_transcript,
    is_learning_summary_pdf_request,
    render_summary_pdf,
)


def _data_url(text: str, mime: str = "text/plain") -> str:
    payload = base64.b64encode(text.encode("utf-8")).decode("ascii")
    return f"data:{mime};base64,{payload}"


def _image_only_pdf_data_url() -> str:
    image = Image.new("RGB", (640, 360), "white")
    draw = ImageDraw.Draw(image)
    draw.text((40, 150), "Homework 3: chain rule", fill="black")
    image_buffer = BytesIO()
    image.save(image_buffer, format="PNG")
    image_buffer.seek(0)
    pdf_buffer = BytesIO()
    canvas = Canvas(pdf_buffer)
    canvas.drawInlineImage(Image.open(image_buffer), 40, 400, width=480, height=270)
    canvas.save()
    payload = base64.b64encode(pdf_buffer.getvalue()).decode("ascii")
    return f"data:application/pdf;base64,{payload}"


class FileHelperTests(unittest.TestCase):
    def test_validate_and_attach_text_file(self):
        files = validate_files(
            [{"name": "notes.txt", "mime": "text/plain", "data": _data_url("分部积分公式")}]
        )
        self.assertEqual(files[0]["name"], "notes.txt")
        self.assertIn("分部积分公式", files[0]["text"])
        attached = attach_files_to_message("请总结这个文件", files)
        self.assertIn("[附件 notes.txt]", attached)
        self.assertIn("分部积分公式", attached)

    def test_image_only_pdf_is_rendered_to_pages(self):
        files = validate_files(
            [{"name": "homework3.pdf", "mime": "application/pdf", "data": _image_only_pdf_data_url()}]
        )
        self.assertEqual(files[0]["name"], "homework3.pdf")
        self.assertTrue(files[0]["images"])
        self.assertTrue(files[0]["images"][0].startswith("data:image/jpeg;base64,"))
        attached = attach_files_to_message("详细解答一下这个作业", files)
        self.assertIn("[附件 homework3.pdf]", attached)
        self.assertIn("页面图片", attached)

    def test_reject_unsupported_type(self):
        with self.assertRaises(ValueError):
            validate_files([{"name": "virus.exe", "data": _data_url("nope")}])

    def test_file_generation_request_and_reply_files(self):
        self.assertTrue(is_file_generation_request("请生成一个可下载的 Python 文件"))
        self.assertFalse(is_file_generation_request("请解释这个文件里的代码"))
        returned = build_returned_files(
            "请生成一个可下载的文件",
            "下面是代码：\n```python\nprint('hi')\n```\n",
        )
        self.assertEqual(returned[0]["name"], "reply-1.py")
        self.assertTrue(returned[0]["data"].startswith("data:text/x-python;base64,"))

    def test_learning_summary_pdf_helpers(self):
        self.assertTrue(is_learning_summary_pdf_request("请把当前学习对话总结成 PDF"))
        self.assertFalse(is_learning_summary_pdf_request("请解释这个文件里的代码"))
        transcript = history_to_transcript(
            [
                {"role": "user", "content": "什么是链式法则？"},
                {"role": "assistant", "content": "先对外层求导，再乘以内层导数。"},
            ]
        )
        self.assertIn("链式法则", transcript)
        pdf_bytes = render_summary_pdf("学习对话总结", "学习主题\n链式法则")
        self.assertTrue(pdf_bytes.startswith(b"%PDF"))
        math_pdf = render_summary_pdf(
            "学习对话总结",
            "已讨论要点\n\\[\ny=-\\frac{5}{2}\n\\]",
        )
        self.assertTrue(math_pdf.startswith(b"%PDF"))
        extracted = "\n".join((page.extract_text() or "") for page in PdfReader(BytesIO(math_pdf)).pages)
        self.assertNotIn(r"\frac", extracted)


class FileApiTests(unittest.TestCase):
    def test_upload_and_return_file_in_mock_mode(self):
        from fastapi.testclient import TestClient
        from backend import main

        with (
            patch.object(main.settings, "mock_mode", True),
            patch.object(main.event_logger, "write"),
            patch.object(main.state_store, "update"),
            TestClient(main.app) as http,
        ):
            uploaded = http.post(
                "/api/v1/chat",
                json={
                    "message": "请总结这个文件",
                    "mode": "raw",
                    "files": [
                        {
                            "name": "notes.txt",
                            "mime": "text/plain",
                            "data": _data_url("今天学习了链式法则。"),
                        }
                    ],
                },
            )
            self.assertEqual(uploaded.status_code, 200)
            body = uploaded.json()
            self.assertIn("[附件 notes.txt]", body["resolved_message"])
            self.assertIn("今天学习了链式法则。", body["resolved_message"])
            self.assertEqual(body["files"], [])

            scanned = http.post(
                "/api/v1/chat",
                json={
                    "message": "详细解答一下这个作业",
                    "mode": "raw",
                    "files": [
                        {
                            "name": "homework3.pdf",
                            "mime": "application/pdf",
                            "data": _image_only_pdf_data_url(),
                        }
                    ],
                },
            )
            self.assertEqual(scanned.status_code, 200)
            scanned_body = scanned.json()
            self.assertIn("[附件 homework3.pdf]", scanned_body["resolved_message"])
            self.assertTrue(scanned_body["input_images"])

            generated = http.post(
                "/api/v1/chat",
                json={"message": "请生成一个可下载的文件", "mode": "raw"},
            )
            self.assertEqual(generated.status_code, 200)
            files = generated.json()["files"]
            self.assertEqual(len(files), 1)
            self.assertEqual(files[0]["name"], "demo-reply.md")

            guided = http.post(
                "/api/v1/chat",
                json={"message": "这是作业，请生成一个可下载的完整答案文件"},
            )
            self.assertEqual(guided.status_code, 200)
            self.assertNotEqual(guided.json()["policy"]["intervention_level"], "L0")
            self.assertEqual(guided.json()["files"], [])

            empty_summary = http.post(
                "/api/v1/chat",
                json={"message": "请把当前学习对话总结成 PDF"},
            )
            self.assertEqual(empty_summary.status_code, 200)
            self.assertEqual(empty_summary.json()["files"], [])

            summary = http.post(
                "/api/v1/chat",
                json={
                    "message": "请把当前学习对话总结成 PDF",
                    "history": [
                        {"role": "user", "content": "什么是链式法则？"},
                        {"role": "assistant", "content": "先对外层求导，再乘以内层导数。"},
                    ],
                },
            )
            self.assertEqual(summary.status_code, 200)
            files = summary.json()["files"]
            self.assertEqual(len(files), 1)
            self.assertEqual(files[0]["name"], "learning-summary.pdf")
            self.assertTrue(files[0]["data"].startswith("data:application/pdf;base64,"))


if __name__ == "__main__":
    unittest.main()
