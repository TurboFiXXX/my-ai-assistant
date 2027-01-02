"""Проверки голосовой команды с ключевым словом и голосовым подтверждением."""

import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from myai.core import voice
from myai.bridge import server as srv


class VoiceHelpersTests(unittest.TestCase):
    def test_wake_word_and_strip(self):
        self.assertTrue(voice.has_wake_word("Алекс, включи лампу"))
        self.assertTrue(voice.has_wake_word("включи лампу, алекс"))
        self.assertFalse(voice.has_wake_word("включи лампу"))
        self.assertEqual(voice.strip_wake_word("Алекс, включи лампу"), "включи лампу")
        self.assertEqual(voice.strip_wake_word("включи лампу Алекс"), "включи лампу")

    def test_voice_confirm_kind(self):
        self.assertEqual(voice.voice_confirm_kind("да"), "yes")
        self.assertEqual(voice.voice_confirm_kind("Да, подтверждаю"), "yes")
        self.assertEqual(voice.voice_confirm_kind("нет"), "no")
        self.assertEqual(voice.voice_confirm_kind("отмена"), "no")
        self.assertIsNone(voice.voice_confirm_kind("расскажи про погоду"))


class VoiceCommandFlowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.prev_pending = srv.VOICE_PENDING
        srv.VOICE_PENDING = None
        self.integrations = {
            "url": "http://127.0.0.1:8123", "token": "secret-token",
            "allowed_entities": ["switch.lamp", "lock.door"],
        }
        self.states = [
            {"entity_id": "switch.lamp", "state": "off", "attributes": {"friendly_name": "Лампа"}},
            {"entity_id": "lock.door", "state": "locked", "attributes": {"friendly_name": "Дверь"}},
        ]

    def tearDown(self):
        srv.VOICE_PENDING = self.prev_pending
        self.tmp.cleanup()

    def _voice(self, text):
        return {"text": text, "error": ""}

    def test_two_step_voice_confirmation(self):
        with patch.object(srv, "transcribe_voice", side_effect=[self._voice("Алекс, включи лампу"), self._voice("да")]), patch.object(
            srv, "homeassistant_status", return_value={"configured": True}
        ), patch.object(srv, "load_integrations", return_value=self.integrations), patch.object(
            srv.ha, "_request", return_value=self.states
        ), patch.object(srv, "load_language_setting", return_value="ru"), patch.object(
            srv.ha, "execute_action", return_value={"ok": True, "service": "switch.turn_on"}
        ) as execute:
            step1 = srv.handle_voice_command()
            self.assertEqual(step1["status"], "confirm")
            self.assertIn("Лампа", step1["spoken"])
            self.assertIn("да", step1["spoken"].lower())
            self.assertIsNotNone(srv.VOICE_PENDING)
            step2 = srv.handle_voice_command()
        self.assertEqual(step2["status"], "executed")
        self.assertIn("Готово", step2["spoken"])
        self.assertIsNone(srv.VOICE_PENDING)
        execute.assert_called_once()
        self.assertTrue(execute.call_args.kwargs.get("confirmed"))

    def test_cancel_without_execution(self):
        with patch.object(srv, "transcribe_voice", side_effect=[self._voice("Алекс, включи лампу"), self._voice("нет")]), patch.object(
            srv, "homeassistant_status", return_value={"configured": True}
        ), patch.object(srv, "load_integrations", return_value=self.integrations), patch.object(
            srv.ha, "_request", return_value=self.states
        ), patch.object(srv.ha, "execute_action") as execute:
            srv.handle_voice_command()
            step2 = srv.handle_voice_command()
        self.assertEqual(step2["status"], "cancelled")
        execute.assert_not_called()

    def test_lock_requires_button_not_voice(self):
        with patch.object(srv, "transcribe_voice", return_value=self._voice("Алекс, открой дверь")), patch.object(
            srv, "homeassistant_status", return_value={"configured": True}
        ), patch.object(srv, "load_integrations", return_value=self.integrations), patch.object(
            srv.ha, "_request", return_value=self.states
        ), patch.object(srv.ha, "propose_action") as propose:
            result = srv.handle_voice_command()
        self.assertEqual(result["status"], "needs_button")
        self.assertIsNone(srv.VOICE_PENDING)
        propose.assert_not_called()

    def test_cover_script_scene_require_button(self):
        for entity_id in ("cover.gate", "script.open_all", "scene.leaving"):
            with self.subTest(entity_id=entity_id), patch.object(
                srv, "transcribe_voice", return_value=self._voice("Алекс, включи устройство")
            ), patch.object(srv, "homeassistant_status", return_value={"configured": True}), patch.object(
                srv, "load_integrations", return_value=self.integrations
            ), patch.object(srv.ha, "parse_chat_command", return_value=(entity_id, "turn_on")), patch.object(
                srv.ha, "propose_action"
            ) as propose:
                result = srv.handle_voice_command()
            self.assertEqual(result["status"], "needs_button")
            self.assertEqual(result["text"], "включи устройство")
            propose.assert_not_called()

    def test_voice_settings_are_bounded_and_apply_to_transcribe(self):
        from myai import config
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "voice_settings.json"
            with patch.object(config, "VOICE_SETTINGS_PATH", path):
                saved = config.save_voice_settings({
                    "wake_word": "  Алиса  ", "timeout": 99, "sensitivity": 200,
                    "speak_confirmations": False, "rate": 3, "volume": 80,
                })
                self.assertEqual(saved["wake_word"], "Алиса")
                self.assertEqual(saved["timeout"], 20)
                self.assertEqual(saved["sensitivity"], 100)
                self.assertFalse(saved["speak_confirmations"])
                self.assertEqual(config.load_voice_settings()["rate"], 3)
                self.assertTrue(voice.is_confident_transcript("да", 0))
                self.assertFalse(voice.is_confident_transcript("а", 80))
                self.assertTrue(voice.has_wake_word("алиса, включи свет", "Алиса"))

    def test_wake_endpoints(self):
        import json as _json
        import threading
        import urllib.error
        import urllib.request
        from http.server import ThreadingHTTPServer
        from myai.bridge.server import BridgeHandler

        prev_token = srv.TOKEN
        srv.TOKEN = "test-token"
        server = ThreadingHTTPServer(("127.0.0.1", 0), BridgeHandler)
        port = server.server_address[1]
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{port}"

        def post(path, payload=None):
            data = _json.dumps(payload or {}).encode("utf-8")
            req = urllib.request.Request(
                base + path, data=data,
                headers={"X-Bridge-Token": "test-token", "Content-Type": "application/json"},
                method="POST",
            )
            try:
                with urllib.request.urlopen(req, timeout=10) as resp:
                    return resp.status, _json.loads(resp.read().decode("utf-8"))
            except urllib.error.HTTPError as exc:
                return exc.code, _json.loads(exc.read().decode("utf-8"))

        try:
            code, data = post("/api/voice/wake/start")
            self.assertEqual(code, 200)
            self.assertIn("wake_word", data)
            code, data = post("/api/voice/wake/poll")
            self.assertEqual(code, 200)
            self.assertIn("text", data)
            code, data = post("/api/voice/wake/stop")
            self.assertEqual(code, 200)
            self.assertFalse(data["active"])
        finally:
            server.shutdown()
            server.server_close()
            srv.TOKEN = prev_token

    def test_without_wake_word_is_ignored(self):
        with patch.object(srv, "transcribe_voice", return_value=self._voice("включи лампу")):
            result = srv.handle_voice_command()
        self.assertEqual(result["status"], "ignored")
        self.assertEqual(result["text"], "включи лампу")


if __name__ == "__main__":
    unittest.main()
