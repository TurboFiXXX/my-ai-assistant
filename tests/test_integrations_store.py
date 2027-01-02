import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from myai.core import integrations_store as store


def fake_dpapi(raw, protect):
    return raw[::-1]


@patch.object(store.secrets_store, "_dpapi_transform", fake_dpapi)
class IntegrationsStoreTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "integrations.json"

    def test_save_keeps_no_plain_token(self):
        store.save(self.path, {"ha_url": "http://ha", "ha_token": "secret-token"})
        self.assertNotIn("secret-token", self.path.read_text(encoding="utf-8"))
        self.assertEqual(store.load(self.path)["token"], "secret-token")

    def test_plain_token_is_migrated(self):
        self.path.write_text(json.dumps({"ha_url": "http://ha", "ha_token": "secret-token"}), encoding="utf-8")
        self.assertEqual(store.load(self.path)["token"], "secret-token")
        self.assertNotIn("secret-token", self.path.read_text(encoding="utf-8"))

    def test_failed_encryption_does_not_lose_token(self):
        self.path.write_text(json.dumps({"ha_token": "secret-token"}), encoding="utf-8")
        with patch.object(store.secrets_store, "_dpapi_transform", side_effect=OSError):
            self.assertEqual(store.load(self.path)["token"], "secret-token")
        self.assertIn("secret-token", self.path.read_text(encoding="utf-8"))

    def test_empty_token_keeps_stored_one(self):
        store.save(self.path, {"ha_token": "secret-token"})
        store.save(self.path, {"ha_url": "http://new", "ha_token": ""})
        self.assertEqual(store.load(self.path)["token"], "secret-token")


if __name__ == "__main__":
    unittest.main()
