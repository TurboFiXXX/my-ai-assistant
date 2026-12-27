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
        cls.tmp = tempfile.TemporaryDirectory()
        cls.previous = {
            "TOKEN": srv.TOKEN, "DB_PATH": srv.DB_PATH,
            "USER_FILES_DIR": srv.USER_FILES_DIR, "TASKS_PATH": srv.TASKS_PATH,
            "INTEGRATIONS_PATH": srv.INTEGRATIONS_PATH,
        }
        import myai.core.homeassistant as ha
        import myai.core.file_actions as fa
        cls.ha = ha
        cls.fa = fa
        cls.ha_previous = {"INTEGRATIONS_PATH": ha.INTEGRATIONS_PATH, "AUDIT_PATH": ha.AUDIT_PATH}
        cls.fa_previous = {"USER_FILES_DIR": fa.USER_FILES_DIR, "AUDIT_PATH": fa.AUDIT_PATH}
        cls.prev_user_files = srv.USER_FILES_DIR
        ha.INTEGRATIONS_PATH = Path(cls.tmp.name) / "integrations.json"
        fa.USER_FILES_DIR = Path(cls.tmp.name) / "Files"
        srv.USER_FILES_DIR = fa.USER_FILES_DIR
        fa.AUDIT_PATH = Path(cls.tmp.name) / "file_audit.jsonl"
        srv.TOKEN = "test-token"
        srv.DB_PATH = Path(cls.tmp.name) / "test_bridge_http.db"
        srv.TASKS_PATH = Path(cls.tmp.name) / "tasks.json"
        srv.INTEGRATIONS_PATH = Path(cls.tmp.name) / "integrations.json"
        srv.USER_FILES_DIR = Path(cls.tmp.name) / "Files"
        srv.USER_FILES_DIR.mkdir(exist_ok=True)
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), BridgeHandler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        for key, value in cls.previous.items():
            setattr(cls.srv, key, value)
        for key, value in cls.ha_previous.items():
            setattr(cls.ha, key, value)
        for key, value in cls.fa_previous.items():
            setattr(cls.fa, key, value)
        cls.srv.USER_FILES_DIR = cls.prev_user_files
        cls.tmp.cleanup()

    def request(self, path, method="GET", payload=None, token="test-token", raw=False):
        headers = {"X-Bridge-Token": token}
        data = None
        if payload is not None:
            data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
            headers["Content-Type"] = "application/json"
        req = urllib.request.Request(self.base + path, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                body = resp.read().decode("utf-8")
                return resp.status, body if raw else json.loads(body)
        except urllib.error.HTTPError as exc:
            body = exc.read().decode("utf-8")
            return exc.code, body if raw else json.loads(body)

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

    def test_conversation_export_and_import(self):
        import myai.bridge.server as srv
        db = srv.Database(srv.DB_PATH)
        conv_id = db.create_conversation()
        db.save_message(conv_id, "user", "Привет, Алекс!")
        db.save_message(conv_id, "assistant", "Привет! Чем помочь?")
        code, md = self.request(f"/api/conversations/{conv_id}/export?format=md", raw=True)
        self.assertEqual(code, 200)
        self.assertIn("# Привет, Алекс!", md)
        self.assertIn("Привет, Алекс!", md)
        code, archive = self.request(f"/api/conversations/{conv_id}/export?format=json", raw=True)
        self.assertEqual(code, 200)
        code, imported = self.request("/api/conversations/import", method="POST", payload={"raw": archive})
        self.assertEqual(code, 200)
        self.assertNotEqual(imported["id"], conv_id)
        code, detail = self.request(f"/api/conversations/{imported['id']}")
        self.assertEqual(len(detail["messages"]), 2)

    def test_homeassistant_whitelist_and_confirmation_http(self):
        code, _ = self.request("/api/homeassistant", method="POST", payload={
            "url": "http://127.0.0.1:8123", "token": "secret",
            "allowed_entities": ["switch.lamp", "automation.bad", "switch.lamp"],
        })
        self.assertEqual(code, 200)
        code, status = self.request("/api/homeassistant")
        self.assertEqual(status["allowed_entities"], ["switch.lamp"])
        code, _ = self.request("/api/homeassistant/propose", method="POST", payload={
            "entity_id": "sensor.temp", "action": "turn_on",
        })
        self.assertEqual(code, 400)
        code, _ = self.request("/api/homeassistant/execute", method="POST", payload={
            "approve_token": "none", "confirmed": False,
        })
        self.assertEqual(code, 400)

    def test_safe_file_actions_http(self):
        code, plan = self.request("/api/files/plan", method="POST", payload={"message": "создай файл: note.txt"})
        self.assertEqual(code, 200)
        self.assertEqual(plan["command"], "create")
        code, proposal = self.request("/api/files/prepare", method="POST", payload={
            "kind": "create", "name": "note.txt", "content": "Привет",
        })
        self.assertEqual(code, 200)
        code, _ = self.request("/api/files/confirm", method="POST", payload={
            "approve_token": proposal["approve_token"], "confirmed": False,
        })
        self.assertEqual(code, 400)
        code, res = self.request("/api/files/confirm", method="POST", payload={
            "approve_token": proposal["approve_token"], "confirmed": True,
        })
        self.assertEqual(code, 200)
        self.assertTrue(res["ok"])
        code, _ = self.request("/api/files/plan", method="POST", payload={"message": "прочитай файл: note.txt"})
        self.assertEqual(code, 200)

    def test_voice_endpoints(self):
        code, _ = self.request("/api/voice/speak", method="POST", payload={"text": "   "})
        self.assertEqual(code, 400)
        code, _ = self.request("/api/voice/stop", method="POST", payload={})
        self.assertEqual(code, 200)
        code, data = self.request("/api/voices")
        self.assertEqual(code, 200)
        self.assertIsInstance(data["voices"], list)

    def test_attachment_path_isolation(self):
        import myai.bridge.server as srv
        self.assertIsNone(srv.resolve_attachment("../assistant_memory.db"))
        self.assertIsNone(srv.resolve_attachment("missing.txt"))
        name = "test_doc.txt"
        doc = srv.USER_FILES_DIR / name
        doc.write_text("Привет из документа", encoding="utf-8")
        try:
            path = srv.resolve_attachment(name)
            self.assertIsNotNone(path)
            self.assertEqual(path.name, name)
            self.assertEqual(srv.extract_document_text(path), "Привет из документа")
        finally:
            doc.unlink(missing_ok=True)

    def test_chat_validation(self):
        code, _ = self.request("/api/chat", method="POST", payload={"message": "   "})
        self.assertEqual(code, 400)

    def test_memory_save_and_load(self):
        code, _ = self.request("/api/memory", method="POST", payload={"rows": "invalid"})
        self.assertEqual(code, 400)
        code, data = self.request("/api/memory", method="POST", payload={
            "rows": [{"category": "Проекты", "content": "Тестовая запись моста", "source": "manual"}]
        })
        self.assertEqual(code, 200)
        self.assertTrue(any(r["content"] == "Тестовая запись моста" for r in data["rows"]))
        code, data = self.request("/api/memory")
        self.assertEqual(code, 200)
        self.assertEqual(len(data["rows"]), 1)

    def test_settings_and_diagnostics_endpoints(self):
        import myai.bridge.server as srv
        prev = srv.USER_FILES_DIR
        srv.USER_FILES_DIR = Path(self.tmp.name) / "empty_files"
        srv.USER_FILES_DIR.mkdir(exist_ok=True)
        try:
            code, settings = self.request("/api/settings")
            self.assertEqual(code, 200)
            for key in ("model", "generation", "personality", "theme", "voice", "models", "ollama_ok"):
                self.assertIn(key, settings)
            code, diagnostics = self.request("/api/diagnostics")
            self.assertEqual(code, 200)
            self.assertTrue(isinstance(diagnostics["results"], list) and diagnostics["results"])
            code, files = self.request("/api/files")
            self.assertEqual(code, 200)
            self.assertEqual(files["files"], [])
        finally:
            srv.USER_FILES_DIR = prev

    def test_activity_range_endpoint(self):
        for key, expected in (("day", 24), ("week", 7), ("month", 30)):
            code, data = self.request(f"/api/activity?range={key}")
            self.assertEqual(code, 200)
            self.assertEqual(data["range"], key)
            self.assertEqual(len(data["activity"]), expected)
        code, data = self.request("/api/activity?range=unknown")
        self.assertEqual(code, 200)
        self.assertEqual(data["range"], "week")

    def test_tasks_endpoint(self):
        code, _ = self.request("/api/tasks", method="POST", payload={"tasks": "bad"})
        self.assertEqual(code, 400)
        code, data = self.request("/api/tasks", method="POST", payload={
            "tasks": [{"title": "Тестовая задача", "done": True, "progress": 100}]
        })
        self.assertEqual(code, 200)
        self.assertEqual(data["tasks"][0]["title"], "Тестовая задача")
        code, data = self.request("/api/tasks")
        self.assertEqual(code, 200)
        self.assertEqual(len(data["tasks"]), 1)

    def test_computer_tools_and_homeassistant_endpoints(self):
        code, computer = self.request("/api/computer")
        self.assertEqual(code, 200)
        for key in ("available", "os", "cpu_count", "uptime", "top_processes"):
            self.assertIn(key, computer)
        code, tools = self.request("/api/tools")
        self.assertEqual(code, 200)
        for key in ("version", "capabilities", "backups"):
            self.assertIn(key, tools)
        code, ha = self.request("/api/homeassistant")
        self.assertEqual(code, 200)
        self.assertFalse(ha["configured"])
        self.assertIn("note", ha)
        code, _ = self.request("/api/open_search", method="POST", payload={"query": "   "})
        self.assertEqual(code, 400)


if __name__ == "__main__":
    unittest.main()
