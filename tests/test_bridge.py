"""Проверки локального моста myai.bridge для нового Tauri-интерфейса."""

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path

from myai.bridge.server import (
    BridgeHandler,
    activity_series,
    build_chat_messages,
    build_dashboard,
    relative_time,
)
from myai.core.database import Database


class BridgeDashboardTests(unittest.TestCase):
    def test_dashboard_payload_shape(self):
        data = build_dashboard()
        for key in ("ollama", "database", "memory", "activity", "recent", "system"):
            self.assertIn(key, data)

        self.assertIsInstance(data["ollama"]["ok"], bool)
        self.assertTrue(data["ollama"]["model"])
        self.assertIsInstance(data["ollama"]["models"], list)
        self.assertIsInstance(data["database"]["ok"], bool)
        self.assertGreaterEqual(data["database"]["conversations"], 0)
        self.assertGreaterEqual(data["database"]["messages"], 0)
        self.assertGreaterEqual(data["memory"]["count"], 0)

        self.assertEqual(len(data["activity"]), 7)
        for day in data["activity"]:
            self.assertIn("date", day)
            self.assertIn("label", day)
            self.assertGreaterEqual(day["count"], 0)

        sys = data["system"]
        for key in ("cpu", "ram", "ram_used_gb", "ram_total_gb", "gpu", "disks"):
            self.assertIn(key, sys)
        self.assertIsInstance(sys["disks"], dict)

    def test_activity_series_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "test_bridge.db")
            series = activity_series(db, days=7)
        self.assertEqual(len(series), 7)
        self.assertTrue(all(item["count"] == 0 for item in series))
        self.assertEqual(len({item["label"] for item in series}), 7)

    def test_relative_time(self):
        now = datetime.now()
        self.assertEqual(relative_time(now.isoformat(timespec="seconds")), "только что")
        self.assertIn("мин", relative_time((now - timedelta(minutes=5)).isoformat(timespec="seconds")))
        self.assertIn("ч.", relative_time((now - timedelta(hours=3)).isoformat(timespec="seconds")))
        self.assertIn("дн.", relative_time((now - timedelta(days=2)).isoformat(timespec="seconds")))
        self.assertEqual(relative_time("не дата"), "")

    def test_build_chat_messages_includes_system_and_user(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "chat.db")
            conv_id = db.create_conversation()
            db.save_message(conv_id, "user", "Привет, Алекс!")
            messages, generation = build_chat_messages(db, conv_id, "Привет, Алекс!")
        self.assertEqual(messages[0]["role"], "system")
        self.assertEqual(messages[-1]["role"], "user")
        self.assertEqual(messages[-1]["content"], "Привет, Алекс!")
        self.assertIn("temperature", generation)


class BridgeHttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import myai.bridge.server as srv
        cls.srv = srv
        cls.previous_token = srv.TOKEN
        srv.TOKEN = "test-token"
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), BridgeHandler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        cls.srv.TOKEN = cls.previous_token

    def request(self, path, method="GET", payload=None, token="test-token"):
        headers = {"X-Bridge-Token": token}
        data = None
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_unauthorized(self):
        code, _ = self.request("/api/conversations", token="wrong")
        self.assertEqual(code, 401)

    def test_conversation_crud(self):
        code, created = self.request("/api/conversations", method="POST", payload={})
        self.assertEqual(code, 200)
        conv_id = created["id"]
        try:
            code, data = self.request(f"/api/conversations/{conv_id}")
            self.assertEqual(code, 200)
            self.assertEqual(data["title"], "Новый чат")
            self.assertEqual(data["messages"], [])
            code, listing = self.request("/api/conversations")
            self.assertEqual(code, 200)
            self.assertTrue(any(c["id"] == conv_id for c in listing["conversations"]))
        finally:
            code, _ = self.request(f"/api/conversations/{conv_id}", method="DELETE")
            self.assertEqual(code, 200)

    def test_chat_validation(self):
        code, _ = self.request("/api/chat", method="POST", payload={"message": "   "})
        self.assertEqual(code, 400)


if __name__ == "__main__":
    unittest.main()
