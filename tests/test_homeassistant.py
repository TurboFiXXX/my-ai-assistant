"""Тесты безопасного управления Home Assistant (без реального сервера)."""

import json
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from myai.core import homeassistant as ha


class FakeHAHandler(BaseHTTPRequestHandler):
    calls = []

    def do_GET(self):
        if self.path == "/api/":
            body = json.dumps({"message": "API running"}).encode()
        elif self.path == "/api/states":
            body = json.dumps([
                {"entity_id": "switch.lamp", "state": "off", "attributes": {"friendly_name": "Лампа"}},
                {"entity_id": "sensor.temp", "state": "21", "attributes": {"friendly_name": "Температура"}},
                {"entity_id": "automation.boot", "state": "on", "attributes": {}},
            ]).encode()
        else:
            self.send_response(404)
            self.end_headers()
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        length = int(self.headers.get("Content-Length", "0"))
        FakeHAHandler.calls.append((self.path, self.rfile.read(length).decode("utf-8"), self.headers.get("Authorization")))
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(b"[]")

    def log_message(self, *args):
        pass


class HomeAssistantSafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        cls.previous_audit = ha.AUDIT_PATH
        cls.previous_integrations = ha.INTEGRATIONS_PATH
        ha.AUDIT_PATH = Path(cls.tmp.name) / "ha_audit.jsonl"
        ha.INTEGRATIONS_PATH = Path(cls.tmp.name) / "integrations.json"
        FakeHAHandler.calls = []
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), FakeHAHandler)
        cls.port = cls.server.server_address[1]
        cls.thread = threading.Thread(target=cls.server.serve_forever, daemon=True)
        cls.thread.start()
        cls.cfg = {
            "url": f"http://127.0.0.1:{cls.port}",
            "token": "test-token",
            "allowed_entities": ["switch.lamp"],
        }

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.server.server_close()
        ha.AUDIT_PATH = cls.previous_audit
        ha.INTEGRATIONS_PATH = cls.previous_integrations
        cls.tmp.cleanup()

    def test_list_filters_safe_domains_and_marks_whitelist(self):
        data = ha.list_entities(self.cfg)
        self.assertTrue(data["connected"])
        ids = {e["entity_id"]: e for e in data["entities"]}
        self.assertNotIn("automation.boot", ids)
        self.assertTrue(ids["switch.lamp"]["allowed"])
        self.assertTrue(ids["switch.lamp"]["controllable"])
        self.assertFalse(ids["sensor.temp"]["allowed"])
        self.assertFalse(ids["sensor.temp"]["controllable"])

    def test_propose_rejects_forbidden_targets_and_actions(self):
        with self.assertRaises(ValueError):
            ha.propose_action(self.cfg, "automation.boot", "turn_on")
        with self.assertRaises(ValueError):
            ha.propose_action(self.cfg, "sensor.temp", "turn_on")
        with self.assertRaises(ValueError):
            ha.propose_action(self.cfg, "switch.lamp", "delete")
        with self.assertRaises(ValueError):
            ha.propose_action(self.cfg, "switch.lamp;drop", "turn_on")

    def test_execute_requires_confirmation_and_calls_whitelisted_service(self):
        FakeHAHandler.calls.clear()
        proposal = ha.propose_action(self.cfg, "switch.lamp", "turn_on")
        with self.assertRaises(ValueError):
            ha.execute_action(self.cfg, proposal["approve_token"], False)
        self.assertEqual(FakeHAHandler.calls, [])
        result = ha.execute_action(self.cfg, proposal["approve_token"], True)
        self.assertTrue(result["ok"])
        self.assertEqual(result["service"], "switch.turn_on")
        self.assertEqual(len(FakeHAHandler.calls), 1)
        self.assertEqual(FakeHAHandler.calls[0][0], "/api/services/switch/turn_on")
        self.assertIn("switch.lamp", FakeHAHandler.calls[0][1])
        self.assertEqual(FakeHAHandler.calls[0][2], "Bearer test-token")
        # Одноразовый токен
        with self.assertRaises(ValueError):
            ha.execute_action(self.cfg, proposal["approve_token"], True)
        # Аудит записан без токена
        audit_text = ha.AUDIT_PATH.read_text(encoding="utf-8")
        self.assertIn("ha_action_executed", audit_text)
        self.assertNotIn("test-token", audit_text)

    def test_parse_chat_command_matches_whitelist_and_rejects_unknown(self):
        self.assertEqual(ha.parse_chat_command("включи лампу", self.cfg), ("switch.lamp", "turn_on"))
        self.assertEqual(ha.parse_chat_command("выключи switch.lamp", self.cfg), ("switch.lamp", "turn_off"))
        self.assertIsNone(ha.parse_chat_command("что ты умеешь?", self.cfg))
        with self.assertRaises(ValueError):
            ha.parse_chat_command("включи температуру", self.cfg)
        with self.assertRaises(ValueError):
            ha.parse_chat_command("включи automation.boot", self.cfg)


if __name__ == "__main__":
    unittest.main()
