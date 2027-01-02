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
        import myai.config as cfg
        import myai.core.secrets_store as store
        cls.cfg = cfg
        cls.store = store
        cls.cfg_previous = {
            "MODEL_SETTINGS_PATH": cfg.MODEL_SETTINGS_PATH,
            "CLOUD_SETTINGS_PATH": cfg.CLOUD_SETTINGS_PATH,
        }
        cls.store_previous = {
            "DATA_DIR": store.DATA_DIR, "_KEY_FILE": store._KEY_FILE,
        }
        cfg.MODEL_SETTINGS_PATH = Path(cls.tmp.name) / "model_settings.json"
        cfg.CLOUD_SETTINGS_PATH = Path(cls.tmp.name) / "cloud_settings.json"
        store.DATA_DIR = Path(cls.tmp.name)
        store._KEY_FILE = Path(cls.tmp.name) / "cloud_api_key.dpapi"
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
        for key, value in cls.cfg_previous.items():
            setattr(cls.cfg, key, value)
        for key, value in cls.store_previous.items():
            setattr(cls.store, key, value)
        cls.srv.USER_FILES_DIR = cls.prev_user_files
        cls.tmp.cleanup()

    def request(self, path, method="GET", payload=None, token="test-token", raw=False, lang="ru"):
        headers = {"X-Bridge-Token": token, "X-App-Language": lang}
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

    def test_cloud_settings_and_api_key_never_leak(self):
        from unittest.mock import patch
        secret = "sk-test-secret-never-returned"
        with patch.object(self.store, "_dpapi_transform", return_value=b"encrypted"):
            code, settings = self.request("/api/settings", method="POST", payload={
                "model": {"provider": "ollama", "local_model": "qwen3:8b"},
                "cloud": {
                    "service": "openrouter",
                    "base_url": "https://openrouter.ai/api/v1/",
                    "model": "demo-model",
                    "api_key": secret,
                },
            })
            self.assertEqual(code, 200)
            self.assertTrue(settings["cloud"]["has_key"])
            self.assertNotIn(secret, json.dumps(settings))

            code, settings = self.request("/api/settings")
            self.assertEqual(code, 200)
            self.assertTrue(settings["cloud"]["has_key"])
            self.assertNotIn(secret, json.dumps(settings))
            self.assertNotIn("api_key", settings["cloud"])

            with patch("myai.bridge.server.load_api_key", return_value=""):
                code, _ = self.request("/api/models/cloud", method="POST", payload={
                    "action": "list", "cloud": {"base_url": "https://api.example.test/v1"},
                })
                self.assertEqual(code, 400)

            code, settings = self.request("/api/settings", method="POST", payload={
                "cloud": {"clear_key": True},
            })
            self.assertEqual(code, 200)
            self.assertFalse(settings["cloud"]["has_key"])
        self.assertEqual(settings["cloud"]["service"], "openrouter")
        self.assertEqual(settings["cloud"]["base_url"], "https://openrouter.ai/api/v1")
        self.assertEqual(settings["cloud"]["model"], "demo-model")

    def test_cloud_models_and_verify_endpoints(self):
        from unittest.mock import patch
        with patch("myai.bridge.server.load_api_key", return_value="test-key"):
            with patch("myai.bridge.server.cloud.fetch_cloud_models", return_value=["model-a", "model-b"]) as fetch:
                code, data = self.request("/api/models/cloud", method="POST", payload={
                    "action": "list",
                    "cloud": {"service": "custom", "base_url": "https://api.example.test/v1"},
                })
            self.assertEqual(code, 200)
            self.assertEqual(data["models"], ["model-a", "model-b"])
            self.assertEqual(fetch.call_args.args[0]["base_url"], "https://api.example.test/v1")
            self.assertEqual(fetch.call_args.args[1], "test-key")

            with patch("myai.bridge.server.cloud.verify_cloud_connection", return_value=True) as verify:
                code, data = self.request("/api/models/cloud", method="POST", payload={"action": "verify"})
            self.assertEqual(code, 200)
            self.assertTrue(data["ok"])
            self.assertTrue(verify.called)

        code, data = self.request("/api/models/cloud", method="POST", payload={
            "cloud": {"base_url": "http://remote.example.test/v1"},
        })
        self.assertEqual(code, 400)

    def test_cloud_chat_streams_and_saves_answer(self):
        from unittest.mock import patch
        import io
        sse = (
            b'data: {"choices":[{"delta":{"content":"Hello "}}]}\n'
            b'data: {"choices":[{"delta":{"content":"from API"}}]}\n'
            b'data: [DONE]\n'
        )
        with patch("myai.bridge.server.load_api_key", return_value="test-key"), patch.object(
            self.srv, "load_cloud_settings", return_value={
                "provider": "openai_compatible", "service": "custom",
                "base_url": "https://api.example.test/v1", "model": "demo-model",
            }
        ), patch("myai.bridge.server.cloud.open_cloud_request", return_value=io.BytesIO(sse)) as opened, patch(
            "myai.bridge.server.run_auto_memory", return_value=(0, 0)
        ):
            code, raw = self.request("/api/chat", method="POST", payload={
                "message": "Привет", "provider": "openai_compatible", "model": "demo-model",
            }, raw=True)
        self.assertEqual(code, 200)
        self.assertIn('"delta": "Hello "', raw)
        self.assertIn('"delta": "from API"', raw)
        self.assertIn('"done": true', raw)
        self.assertEqual(opened.call_args.args[0].full_url, "https://api.example.test/v1/chat/completions")

    def test_history_search_by_content_and_filters(self):
        from myai.core.memory import search_history_messages

        recent = self.srv.Database(self.srv.DB_PATH).create_conversation()
        old = self.srv.Database(self.srv.DB_PATH).create_conversation()
        db = self.srv.Database(self.srv.DB_PATH)
        db.save_message(old, "user", "Настраиваю ESP32 и MQTT для умного дома")
        db.save_message(recent, "assistant", "Сегодня хорошая погода и зелёный чай")

        results = search_history_messages(db, "как подключить ESP32 к MQTT?")
        self.assertTrue(results)
        self.assertIn("ESP32", results[0]["content"])
        self.assertEqual(results[0]["conversation_id"], old)
        self.assertGreater(results[0]["score"], 0.18)

        by_topic = search_history_messages(db, "ESP32", topic="Умный дом")
        self.assertTrue(any("ESP32" in r["content"] for r in by_topic))
        self.assertFalse(search_history_messages(db, "ESP32", topic="Учёба"))

        code, data = self.request("/api/history/search?q=ESP32&period=all&limit=10")
        self.assertEqual(code, 200)
        self.assertTrue(any("ESP32" in r["content"] for r in data["results"]))
        self.assertEqual(data["period"], "all")

        code, _ = self.request("/api/history/search?q=   ")
        self.assertEqual(code, 200)

    def test_sse_handles_disconnected_client_without_raising(self):
        import io
        handler = object.__new__(BridgeHandler)
        handler.wfile = io.BytesIO()
        self.assertTrue(handler._sse({"delta": "ok"}))
        self.assertIn(b'"delta": "ok"', handler.wfile.getvalue())

        class BrokenWriter:
            def write(self, _chunk):
                raise ConnectionAbortedError("client closed")

            def flush(self):
                pass

        handler.wfile = BrokenWriter()
        self.assertFalse(handler._sse({"delta": "lost"}))

    def test_files_attach_passes_owner_hwnd(self):
        from unittest.mock import patch
        with patch.object(self.srv, "pick_files", return_value=["note.txt"]) as picker:
            code, data = self.request("/api/files/attach", method="POST", payload={"owner_hwnd": 12345})
        self.assertEqual(code, 200)
        self.assertEqual(data["files"], ["note.txt"])
        picker.assert_called_once_with(12345)

    def test_memory_toggle_and_dedupe(self):
        from unittest.mock import patch
        code, data = self.request("/api/memory")
        self.assertEqual(code, 200)
        self.assertIn("rows", data)
        self.assertIn("enabled", data)
        self.assertIn("duplicate_groups", data)

        state = {"enabled": True}
        with patch.object(self.srv, "load_memory_enabled", side_effect=lambda: state["enabled"]), \
             patch.object(self.srv, "save_memory_enabled", side_effect=lambda v: state.update(enabled=bool(v)) or bool(v)):
            code, data = self.request("/api/settings", method="POST", payload={"memory_enabled": False})
            self.assertEqual(code, 200)
            self.assertFalse(data["memory_enabled"])
            code, data = self.request("/api/memory")
            self.assertFalse(data["enabled"])

        # Дедупликация не падает и возвращает список записей + счётчик удалённых
        code, data = self.request("/api/memory/dedupe", method="POST", payload={})
        self.assertEqual(code, 200)
        self.assertIn("rows", data)
        self.assertIsInstance(data["removed"], int)

    def test_diagnostics_report_endpoint(self):
        code, report = self.request("/api/diagnostics/report", raw=True)
        self.assertEqual(code, 200)
        self.assertIn("My AI Assistant", report)
        self.assertIn("Ollama", report)
        self.assertIn("Облачный провайдер", report)
        self.assertIn("Версия приложения", report)
        self.assertNotIn("api_key", report.lower())

        code, report_en = self.request("/api/diagnostics/report", raw=True, lang="en")
        self.assertEqual(code, 200)
        self.assertIn("Diagnostic report", report_en)
        self.assertIn("Cloud provider", report_en)
        self.assertIn("Voice model (Vosk)", report_en)

    def test_onboarding_state_and_checks(self):
        from unittest.mock import patch
        code, data = self.request("/api/onboarding")
        self.assertEqual(code, 200)
        self.assertIn("state", data)
        self.assertIn("checks", data)
        for key in ("bridge", "ollama", "model", "database", "voice", "models"):
            self.assertIn(key, data["checks"])

        from myai import config
        state = {"v": "not_started"}
        def fake_load(): return state["v"]
        def fake_save(v): state["v"] = "completed" if v == "completed" else "skipped"; return state["v"]
        with patch.object(self.srv, "load_onboarding_state", side_effect=fake_load), patch.object(
            self.srv, "save_onboarding_state", side_effect=fake_save
        ):
            code, data = self.request("/api/onboarding", method="POST", payload={"state": "completed"})
            self.assertEqual(code, 200)
            self.assertEqual(data["state"], "completed")
            code, data = self.request("/api/onboarding")
            self.assertEqual(data["state"], "completed")

    def test_cors_allows_language_header(self):
        req = urllib.request.Request(
            self.base + "/api/settings", method="OPTIONS",
            headers={"Origin": "http://tauri.localhost", "Access-Control-Request-Headers": "x-bridge-token, x-app-language"},
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            allowed = resp.headers.get("Access-Control-Allow-Headers", "")
            origin = resp.headers.get("Access-Control-Allow-Origin", "")
            vary = resp.headers.get("Vary", "")
        self.assertEqual(origin, "http://tauri.localhost")
        self.assertIn("Origin", vary)
        self.assertIn("X-App-Language", allowed)
        self.assertIn("X-Bridge-Token", allowed)

        foreign = urllib.request.Request(
            self.base + "/api/settings", method="OPTIONS",
            headers={"Origin": "https://evil.example", "Access-Control-Request-Headers": "x-bridge-token"},
        )
        with urllib.request.urlopen(foreign, timeout=10) as resp:
            self.assertNotIn("Access-Control-Allow-Origin", resp.headers)

    def test_english_backend_payloads_and_metrics(self):
        def get(path, lang="en"):
            req = urllib.request.Request(
                self.base + path, headers={"X-Bridge-Token": "test-token", "X-App-Language": lang},
                method="GET",
            )
            with urllib.request.urlopen(req, timeout=10) as resp:
                return resp.status, json.loads(resp.read().decode("utf-8"))

        code, tools = get("/api/tools", "en")
        self.assertEqual(code, 200)
        self.assertIn("CAPABILITY PROFILE", tools["capabilities"])
        self.assertNotIn("КАРТА ФАКТИЧЕСКИХ", tools["capabilities"])

        code, status = get("/api/homeassistant", "en")
        self.assertEqual(code, 200)
        self.assertIn("Enter your Home Assistant address", status["note"])

        code, actions = get("/api/system/actions", "en")
        self.assertEqual(code, 200)
        labels = [b["label"] for b in actions["builtin"]]
        self.assertIn("Open user files folder in Explorer", labels)
        self.assertNotIn("Открыть папку пользовательских файлов в Проводнике", labels)

        code, diag = get("/api/diagnostics", "en")
        self.assertEqual(code, 200)
        names = [r["name"] for r in diag["results"]]
        self.assertIn("SQLite database", names)
        self.assertNotIn("База SQLite", names)

        code, metrics = get("/api/metrics", "en")
        self.assertEqual(code, 200)
        self.assertIn("cpu", metrics["system"])
        self.assertIn("ram", metrics["system"])

    def test_english_chat_commands(self):
        from unittest.mock import patch
        with patch("webbrowser.open", return_value=True) as opened:
            code, data = self.request("/api/chat", method="POST", payload={
                "message": "search the web: local llm benchmarks",
            })
        self.assertEqual(code, 200)
        self.assertTrue(data["search_opened"])
        self.assertIn("Alex does not access the internet", data["message"])
        opened.assert_called_once()

        code, data = self.request("/api/chat", method="POST", payload={
            "message": "remind me to call mom in 2 hours",
        })
        self.assertEqual(code, 200)
        self.assertTrue(data["reminder_created"])
        self.assertIn("Saved reminder", data["message"])

    def test_chat_does_not_create_reminder_without_explicit_time(self):
        from unittest.mock import patch
        with patch("myai.bridge.server.rem.create_reminder") as create, \
             patch.object(self.srv, "OLLAMA_URL", "http://127.0.0.1:1"):
            try:
                self.request("/api/chat", method="POST", payload={"message": "remind me to call mom"})
            except Exception:
                pass
            create.assert_not_called()

    def test_chat_opens_browser_search_without_backend_http(self):
        from unittest.mock import patch
        with patch("webbrowser.open", return_value=True) as opened:
            code, data = self.request("/api/chat", method="POST", payload={
                "message": "найди в интернете: как настроить esp32",
            })
        self.assertEqual(code, 200)
        self.assertTrue(data["search_opened"])
        self.assertEqual(data["query"], "как настроить esp32")
        self.assertIn("yandex.ru/search", data["url"])
        self.assertIn("не выходит в интернет", data["message"])
        opened.assert_called_once()

        code, err = self.request("/api/chat", method="POST", payload={"message": "найди в интернете:   "})
        self.assertEqual(code, 400)

    def test_chat_proposes_homeassistant_action(self):
        from unittest.mock import patch
        with patch.object(self.srv, "homeassistant_status", return_value={"configured": True}), patch.object(
            self.srv, "load_integrations", return_value={
                "url": "http://127.0.0.1:8123", "token": "secret",
                "allowed_entities": ["switch.lamp"],
            }
        ), patch.object(self.ha, "_request", return_value=[
            {"entity_id": "switch.lamp", "state": "off", "attributes": {"friendly_name": "Лампа"}},
        ]):
            code, data = self.request("/api/chat", method="POST", payload={"message": "включи лампу"})
        self.assertEqual(code, 200)
        self.assertIn("ha_proposal", data)
        self.assertEqual(data["ha_proposal"]["entity_id"], "switch.lamp")
        self.assertEqual(data["ha_proposal"]["service"], "switch.turn_on")
        self.assertNotIn("secret", json.dumps(data))

    def test_conversation_list_exposes_metadata(self):
        code, data = self.request("/api/conversations")
        self.assertEqual(code, 200)
        self.assertTrue(data["conversations"])
        conv = data["conversations"][0]
        for key in ("id", "title", "updated_at", "created_at", "message_count", "time"):
            self.assertIn(key, conv)


if __name__ == "__main__":
    unittest.main()
