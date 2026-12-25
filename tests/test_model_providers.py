"""Проверки облачного транспорта и настроек провайдера без сетевых запросов."""

import json
import unittest
from unittest.mock import patch

from myai import config
from myai.core.model_providers import (
    _NoRedirectHandler, build_cloud_request, cloud_stream_content,
    normalize_api_base_url,
)
from myai.core import secrets_store


class CloudProviderTests(unittest.TestCase):
    def test_build_request_uses_openai_compatible_endpoint(self):
        request = build_cloud_request(
            {"base_url": "https://api.example.test/v1/", "model": "demo-model"},
            "secret-token",
            [{"role": "user", "content": "hello"}],
        )
        self.assertEqual(request.full_url, "https://api.example.test/v1/chat/completions")
        self.assertEqual(request.get_header("Authorization"), "Bearer secret-token")
        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(payload["model"], "demo-model")
        self.assertTrue(payload["stream"])
        self.assertNotIn("secret-token", request.data.decode("utf-8"))

    def test_cloud_requests_do_not_follow_redirects(self):
        handler = _NoRedirectHandler()
        self.assertIsNone(
            handler.redirect_request(
                None, None, 302, "Found", {}, "https://attacker.example/collect"
            )
        )

    def test_remote_http_endpoint_rejected(self):
        with self.assertRaises(ValueError):
            build_cloud_request(
                {"base_url": "http://api.example.test/v1", "model": "demo"},
                "secret",
                [{"role": "user", "content": "hello"}],
            )

    def test_local_http_is_allowed_only_for_exact_loopback_hosts(self):
        self.assertEqual(
            normalize_api_base_url("http://localhost:1234/v1/"),
            "http://localhost:1234/v1",
        )
        self.assertEqual(
            normalize_api_base_url("http://127.0.0.1:1234/v1"),
            "http://127.0.0.1:1234/v1",
        )
        for url in (
            "http://localhost.attacker.test/v1",
            "http://127.0.0.1.attacker.test/v1",
            "http://user:pass@localhost:1234/v1",
            "https://api.example.test/v1?redirect=http://localhost",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                normalize_api_base_url(url)

    def test_stream_delta_parsed(self):
        content, done = cloud_stream_content(
            b'data: {"choices":[{"delta":{"content":"Hello"}}]}'
        )
        self.assertEqual(content, "Hello")
        self.assertFalse(done)

    def test_stream_done_marker(self):
        self.assertEqual(cloud_stream_content(b"data: [DONE]"), ("", True))

    def test_cloud_settings_persist_without_api_key(self):
        with patch.object(config, "CLOUD_SETTINGS_PATH") as path:
            path.write_text = unittest.mock.Mock()
            path.parent.mkdir = unittest.mock.Mock()
            config.save_cloud_settings({
                "provider": "openai_compatible",
                "base_url": "https://api.example.test/v1/",
                "model": "demo-model",
                "api_key": "must-not-be-saved",
            })
            saved = json.loads(path.write_text.call_args.args[0])
            self.assertEqual(saved["base_url"], "https://api.example.test/v1")
            self.assertNotIn("api_key", saved)

    def test_selected_provider_persists_without_touching_memory_path(self):
        with patch.object(config, "MODEL_SETTINGS_PATH") as path:
            path.write_text = unittest.mock.Mock()
            path.parent.mkdir = unittest.mock.Mock()
            config.save_model_settings({"provider": "openai_compatible", "local_model": "qwen3:8b"})
            saved = json.loads(path.write_text.call_args.args[0])
            self.assertEqual(saved["provider"], "openai_compatible")
            self.assertEqual(saved["local_model"], "qwen3:8b")
            self.assertNotEqual(config.MODEL_SETTINGS_PATH, config.DB_PATH)

    @unittest.skipUnless(__import__("os").name != "nt", "DPAPI runtime test is Windows-only")
    def test_dpapi_explicitly_requires_windows(self):
        with self.assertRaises(RuntimeError):
            secrets_store._dpapi_transform(b"secret", True)


    @unittest.skipUnless(__import__("os").name == "nt", "DPAPI round-trip test is Windows-only")
    def test_dpapi_round_trip_with_isolated_store(self):
        from pathlib import Path
        import tempfile

        test_key = "unit-test-dpapi-key-not-a-real-credential"
        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir)
            key_file = data_dir / "cloud_api_key.dpapi"
            with patch.object(secrets_store, "DATA_DIR", data_dir), patch.object(
                secrets_store, "_KEY_FILE", key_file
            ):
                secrets_store.save_api_key(test_key)
                self.assertTrue(key_file.is_file())
                encrypted = key_file.read_bytes()
                self.assertTrue(encrypted)
                self.assertNotEqual(encrypted, test_key.encode("utf-8"))
                self.assertNotIn(test_key.encode("utf-8"), encrypted)
                self.assertEqual(secrets_store.load_api_key(), test_key)

                secrets_store.delete_api_key()
                self.assertFalse(key_file.exists())
                self.assertEqual(secrets_store.load_api_key(), "")


if __name__ == "__main__":
    unittest.main()
