from __future__ import annotations

import json
import sys
import threading
import unittest
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from llm_bridge import parse_task_with_llm, test_llm_connection  # noqa: E402


class MockOpenAIHandler(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802
        content_length = int(self.headers.get("Content-Length", "0"))
        payload = json.loads(self.rfile.read(content_length).decode("utf-8"))
        user_text = payload["messages"][-1]["content"]
        if "只回复" in user_text:
            content = "连接成功"
        else:
            content = json.dumps(
                {
                    "title": "完成校园跑",
                    "deadline": "2026-12-07T15:00:00",
                    "duration_minutes": 60,
                    "priority": "高",
                    "category": "生活",
                    "next_action": "先热身，再完成校园跑",
                },
                ensure_ascii=False,
            )
        response = json.dumps({"choices": [{"message": {"content": content}}]}, ensure_ascii=False).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(response)))
        self.end_headers()
        self.wfile.write(response)

    def log_message(self, format: str, *args) -> None:
        return


class LLMBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), MockOpenAIHandler)
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        host, port = cls.server.server_address
        cls.api_base = f"http://{host}:{port}/v1"

    @classmethod
    def tearDownClass(cls) -> None:
        cls.server.shutdown()
        cls.server.server_close()
        cls.thread.join(timeout=3)

    def test_connection(self) -> None:
        ok, message = test_llm_connection("test-key", self.api_base, "mock-model")
        self.assertTrue(ok)
        self.assertIn("连接成功", message)

    def test_api_task_parse(self) -> None:
        result = parse_task_with_llm(
            "今天下午3点前完成校园跑，预计需要1小时",
            now=datetime(2026, 12, 7, 12, 10),
            api_key="test-key",
            api_base=self.api_base,
            model="mock-model",
        )
        self.assertEqual(result["title"], "完成校园跑")
        self.assertEqual(result["duration_minutes"], 60)
        self.assertEqual(result["priority"], "高")
        self.assertIn("API 增强", result["ai_mode"])


if __name__ == "__main__":
    unittest.main()
