"""File upload, extraction, and downloadable reply tests."""

from __future__ import annotations

import base64
import unittest
from unittest.mock import patch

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
