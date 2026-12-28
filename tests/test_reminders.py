"""Проверки локальных напоминаний и команд чата."""

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path

from myai.core import reminders as rem
from myai.bridge.server import BridgeHandler


class ReminderCoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "reminders.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_create_list_done_delete(self):
        entry = rem.create_reminder("  Позвонить маме  ", "2027-01-01T10:00:00", path=self.path)
        self.assertEqual(entry["text"], "Позвонить маме")
        self.assertEqual(len(rem.load_reminders(self.path)), 1)
        rem.mark_done(entry["id"], path=self.path)
        self.assertTrue(rem.load_reminders(self.path)[0]["done"])
        rem.delete_reminder(entry["id"], path=self.path)
        self.assertEqual(rem.load_reminders(self.path), [])

    def test_relative_creation_and_due(self):
        now = datetime(2026, 12, 29, 12, 0, 0)
        entry = rem.create_reminder("Встреча", snooze_minutes=30, path=self.path, now=now)
        self.assertEqual(entry["due_at"], "2026-12-29T12:30:00")
        self.assertEqual(rem.due_reminders(path=self.path, now=now), [])
        after = now + timedelta(minutes=31)
        due = rem.due_reminders(path=self.path, now=after, mark_notified=True)
        self.assertEqual(len(due), 1)
        self.assertEqual(rem.due_reminders(path=self.path, now=after, mark_notified=True), [])

    def test_validation(self):
        with self.assertRaises(ValueError):
            rem.create_reminder("   ", path=self.path)
        with self.assertRaises(ValueError):
            rem.create_reminder("Тест", "не дата", path=self.path)
        with self.assertRaises(ValueError):
            rem.create_reminder("Тест", snooze_minutes=0, path=self.path)
        with self.assertRaises(ValueError):
            rem.mark_done("unknown", path=self.path)


class ReminderBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import myai.bridge.server as srv
        cls.srv = srv
        cls.tmp = tempfile.TemporaryDirectory()
        cls.prev = {
            "TOKEN": srv.TOKEN,
            "REMINDERS_PATH": rem.REMINDERS_PATH,
        }
        srv.TOKEN = "test-token"
        rem.REMINDERS_PATH = Path(cls.tmp.name) / "reminders.json"
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), BridgeHandler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        for key, value in cls.prev.items():
            if key == "REMINDERS_PATH":
                rem.REMINDERS_PATH = value
            else:
                setattr(cls.srv, key, value)
        cls.tmp.cleanup()

    def request(self, path, method="GET", payload=None):
        data = json.dumps(payload).encode("utf-8") if payload is not None else None
        headers = {"X-Bridge-Token": "test-token"}
        if data is not None:
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            return exc.code, json.loads(exc.read().decode("utf-8"))

    def test_chat_creates_reminder_and_http_endpoints(self):
        code, data = self.request("/api/chat", method="POST", payload={
            "message": "напомни мне позвонить через 15 минут",
        })
        self.assertEqual(code, 200)
        self.assertTrue(data["reminder_created"])
        self.assertIn("позвонить", data["reminder"]["text"])
        rid = data["reminder"]["id"]

        code, data = self.request("/api/reminders")
        self.assertEqual(code, 200)
        self.assertTrue(any(r["id"] == rid for r in data["reminders"]))

        code, data = self.request("/api/reminders/due?mark=1")
        self.assertEqual(code, 200)
        self.assertEqual(data["due"], [])

        code, data = self.request("/api/reminders/done", method="POST", payload={"id": rid, "done": True})
        self.assertEqual(code, 200)
        self.assertTrue(next(r for r in data["reminders"] if r["id"] == rid)["done"])

        code, _ = self.request("/api/reminders/delete", method="POST", payload={"id": rid})
        self.assertEqual(code, 200)

        code, _ = self.request("/api/reminders", method="POST", payload={"text": "   "})
        self.assertEqual(code, 400)


if __name__ == "__main__":
    unittest.main()
