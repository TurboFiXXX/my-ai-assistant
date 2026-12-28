"""Проверки безопасного запуска программ с whitelist и подтверждением."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from myai.core import system_actions as sa
from myai.bridge.server import BridgeHandler
from http.server import ThreadingHTTPServer
import threading
import urllib.error
import urllib.request


class SystemActionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.prev = {
            "AUDIT_PATH": sa.AUDIT_PATH,
            "WHITELIST_PATH": sa.WHITELIST_PATH,
            "USER_FILES_DIR": sa.USER_FILES_DIR,
        }
        sa.AUDIT_PATH = self.root / "system_actions_audit.jsonl"
        sa.WHITELIST_PATH = self.root / "allowed_programs.json"
        sa.USER_FILES_DIR = self.root / "Files"
        sa.USER_FILES_DIR.mkdir(exist_ok=True)
        with sa._lock:
            sa._pending.clear()

    def tearDown(self):
        for key, value in self.prev.items():
            setattr(sa, key, value)
        with sa._lock:
            sa._pending.clear()
        self.tmp.cleanup()

    def test_whitelist_rejects_scripts_and_missing_paths(self):
        script = self.root / "bad.ps1"
        script.write_text("Write-Host dangerous", encoding="utf-8")
        exe = self.root / "app.exe"
        exe.write_bytes(b"MZ")
        with self.assertRaises(ValueError):
            sa.save_whitelist([{"name": "Плохой", "path": str(script)}])
        with self.assertRaises(ValueError):
            sa.save_whitelist([{"name": "Нету", "path": str(self.root / "missing.exe")}])
        saved = sa.save_whitelist([{"name": "Мой редактор", "path": str(exe)}])
        self.assertEqual(len(saved), 1)
        self.assertEqual(sa.load_whitelist()["мой редактор"], str(exe.resolve()))

    def test_propose_requires_whitelist_and_rejects_shell_metacharacters(self):
        with self.assertRaisesRegex(ValueError, "не разрешена"):
            sa.propose("запусти программу calc.exe")
        for command in (
            "открой сайт file:///C:/Windows/System32/cmd.exe",
            "открой ссылку javascript:alert(1)",
            "открой сайт https://user:pass@example.com",
        ):
            with self.subTest(command=command), self.assertRaises(ValueError):
                sa.propose(command)
        exe = self.root / "editor.exe"
        exe.write_bytes(b"MZ")
        sa.save_whitelist([{"name": "Редактор", "path": str(exe)}])
        with self.assertRaisesRegex(ValueError, "не разрешена"):
            sa.propose("запусти программу Редактор | calc && del")
        proposal = sa.propose("запусти программу Редактор")
        self.assertEqual(proposal["kind"], "launch")
        self.assertEqual(proposal["target"], "editor.exe")
        self.assertIn("approve_token", proposal)

    def test_confirm_requires_explicit_flag_and_single_use_token(self):
        exe = self.root / "editor.exe"
        exe.write_bytes(b"MZ")
        sa.save_whitelist([{"name": "Редактор", "path": str(exe)}])
        proposal = sa.propose("запусти программу Редактор")
        token = proposal["approve_token"]
        with self.assertRaisesRegex(ValueError, "явное подтверждение"):
            sa.confirm(token, confirmed=False)
        with patch("myai.core.system_actions.subprocess.Popen") as popen:
            result = sa.confirm(token, confirmed=True)
            self.assertTrue(result["ok"])
            popen.assert_called_once()
            args, kwargs = popen.call_args
            self.assertEqual(args[0], [str(exe.resolve())])
            self.assertFalse(kwargs.get("shell", False))
        with self.assertRaisesRegex(ValueError, "уже использовано"):
            sa.confirm(token, confirmed=True)

    def test_expired_token_is_rejected(self):
        proposal = sa.propose("open_files")
        with sa._lock:
            sa._pending[proposal["approve_token"]]["at"] -= 200
        with self.assertRaisesRegex(ValueError, "истёк"):
            sa.confirm(proposal["approve_token"], confirmed=True)

    def test_builtin_actions_and_audit_without_secrets(self):
        proposal = sa.propose("open_taskmgr")
        self.assertEqual(proposal["kind"], "open_taskmgr")
        with patch("myai.core.system_actions.subprocess.Popen"):
            sa.confirm(proposal["approve_token"], confirmed=True)
        rows = sa.recent_audit()
        self.assertTrue(any(r["event"] == "system_action_executed" for r in rows))
        self.assertNotIn("approve_token", json.dumps(rows))


class SystemActionsBridgeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import myai.bridge.server as srv
        cls.srv = srv
        cls.tmp = tempfile.TemporaryDirectory()
        cls.prev_token = srv.TOKEN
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
        cls.srv.TOKEN = cls.prev_token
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

    def test_chat_proposes_action_without_executing(self):
        code, data = self.request("/api/chat", method="POST", payload={"message": "открой папку"})
        self.assertEqual(code, 200)
        self.assertEqual(data["action_proposal"]["kind"], "open_files")
        token = data["action_proposal"]["approve_token"]
        code, err = self.request("/api/system/actions/confirm", method="POST", payload={
            "approve_token": token, "confirmed": False,
        })
        self.assertEqual(code, 400)
        code, data = self.request("/api/system/actions")
        self.assertEqual(code, 200)
        self.assertIn("allowed_programs", data)
        self.assertIn("audit", data)
        self.assertIn("builtin", data)


if __name__ == "__main__":
    unittest.main()
