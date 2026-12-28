"""Проверки автоматических бэкапов, ротации и безопасного восстановления."""

import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from myai.core import backup_schedule as bs
from myai.bridge.server import BridgeHandler


class BackupScheduleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.prev = {"DATA_DIR": bs.DATA_DIR, "SETTINGS_PATH": bs.SETTINGS_PATH}
        bs.DATA_DIR = self.root
        bs.SETTINGS_PATH = self.root / "backup_settings.json"
        (self.root / "Backups").mkdir(exist_ok=True)
        (self.root / "Files").mkdir(exist_ok=True)

    def tearDown(self):
        for key, value in self.prev.items():
            setattr(bs, key, value)
        self.tmp.cleanup()

    def _touch_backup(self, name, when):
        path = self.root / "Backups" / name
        path.write_bytes(b"PK\x05\x06" + b"\x00" * 18)
        import os
        os.utime(path, (when.timestamp(), when.timestamp()))

    def test_settings_are_bounded(self):
        saved = bs.save_backup_settings({
            "auto_enabled": False, "interval_hours": 0, "keep_count": 999,
        })
        self.assertFalse(saved["auto_enabled"])
        self.assertEqual(saved["interval_hours"], 1)
        self.assertEqual(saved["keep_count"], 50)
        self.assertEqual(bs.load_backup_settings()["keep_count"], 50)

    def test_auto_backup_skipped_when_recent_and_creates_when_due(self):
        self._touch_backup("MyAI_backup_old.zip", datetime.now() - timedelta(hours=2))
        res = bs.maybe_auto_backup(now=datetime.now())
        self.assertFalse(res["created"])
        self.assertEqual(res["reason"], "recent")

        self._touch_backup("MyAI_backup_old.zip", datetime.now() - timedelta(hours=30))

        def fake_create():
            path = self.root / "Backups" / "MyAI_backup_new.zip"
            path.write_bytes(b"zip")
            return path

        with patch.object(bs.backup, "create_data_backup", side_effect=fake_create):
            res = bs.maybe_auto_backup(now=datetime.now())
        self.assertTrue(res["created"])
        self.assertEqual(res["name"], "MyAI_backup_new.zip")

    def test_rotation_and_delete_validation(self):
        now = datetime.now()
        for i in range(5):
            self._touch_backup(f"MyAI_backup_{i}.zip", now - timedelta(hours=i))
        bs.save_backup_settings({"keep_count": 2})
        self.assertEqual(bs.rotate_backups(), 3)
        self.assertEqual(len(bs.list_backups()), 2)
        with self.assertRaises(ValueError):
            bs.delete_backup("assistant_memory.db")
        with self.assertRaises(ValueError):
            bs.delete_backup("MyAI_backup_missing.zip")
        bs.delete_backup(bs.list_backups()[0]["name"])
        self.assertEqual(len(bs.list_backups()), 1)

    def test_restore_calls_safety_backup_and_validated_restore(self):
        self._touch_backup("MyAI_backup_test.zip", datetime.now())
        with patch.object(bs.backup, "create_data_backup", return_value=self.root / "safety.zip") as safety, patch.object(
            bs.backup, "restore_data_backup"
        ) as restore:
            result = bs.restore_with_safety("MyAI_backup_test.zip")
        self.assertTrue(result["ok"])
        self.assertEqual(result["safety_backup"], "safety.zip")
        safety.assert_called_once()
        restore.assert_called_once()


class BackupBridgeTests(unittest.TestCase):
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

    def test_backup_endpoints_and_confirmation(self):
        with patch.object(self.srv.backup_schedule, "load_backup_settings", return_value={
            "auto_enabled": True, "interval_hours": 24, "keep_count": 14,
        }), patch.object(self.srv.backup_schedule, "list_backups", return_value=[]), patch.object(
            self.srv.backup_schedule, "restore_with_safety", return_value={"ok": True, "safety_backup": "safety.zip"}
        ) as restore:
            code, data = self.request("/api/backups")
            self.assertEqual(code, 200)
            self.assertTrue(data["settings"]["auto_enabled"])

            code, _ = self.request("/api/backups/restore", method="POST", payload={"name": "b.zip"})
            self.assertEqual(code, 400)
            restore.assert_not_called()

            code, data = self.request("/api/backups/restore", method="POST", payload={
                "name": "b.zip", "confirmed": True,
            })
            self.assertEqual(code, 200)
            self.assertTrue(data["ok"])
            restore.assert_called_once_with("b.zip")


if __name__ == "__main__":
    unittest.main()
