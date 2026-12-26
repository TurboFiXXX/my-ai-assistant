"""Проверки облачного транспорта без внешних сетевых запросов."""

import io
import json
import threading
import unittest
import urllib.error
import urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

from myai import config
from myai.core.model_providers import (
    _NoRedirectHandler, build_cloud_request, cloud_stream_content,
    normalize_api_base_url, open_cloud_request, fetch_cloud_models,
)
from myai.core import secrets_store
from myai.workers.ollama_workers import ChatWorker


class CloudProviderTests(unittest.TestCase):
    def test_chat_worker_exposes_cancellation_state(self):
        worker = ChatWorker("qwen3:8b", [{"role": "user", "content": "hello"}])
        self.assertFalse(worker.was_cancelled)
        worker.stop()
        self.assertTrue(worker.was_cancelled)

    def _run_chat_worker(self, provider, response_bytes, *, error=None):
        settings = (
            {"provider": "openai_compatible", "base_url": "https://api.example.test/v1", "model": "demo"}
            if provider == "cloud" else {"provider": "ollama"}
        )
        worker = ChatWorker("qwen3:8b", [{"role": "user", "content": "hello"}],
                            provider_settings=settings, api_key="test-key")
        pieces, finished, failed = [], [], []
        worker.piece.connect(pieces.append)
        worker.finished_text.connect(finished.append)
        worker.failed.connect(failed.append)
        response = io.BytesIO(response_bytes)
        transport = "myai.workers.ollama_workers.open_cloud_request" if provider == "cloud" else "myai.workers.ollama_workers.urllib.request.urlopen"
        builder = "myai.workers.ollama_workers.build_cloud_request" if provider == "cloud" else "myai.workers.ollama_workers.build_chat_request"
        with patch(builder, return_value=object()), patch(transport, side_effect=error or (lambda *args, **kwargs: response)):
            worker.run()
        return pieces, finished, failed

    def test_local_chat_worker_streams_and_finishes_on_ollama_done_marker(self):
        payload = (
            b'{"message":{"content":"Hello "},"done":false}\n'
            b'{"message":{"content":"world"},"done":false}\n'
            b'{"done":true}\n'
        )
        pieces, finished, failed = self._run_chat_worker("local", payload)
        self.assertEqual(pieces, ["Hello ", "world"])
        self.assertEqual(finished, ["Hello world"])
        self.assertEqual(failed, [])

    def test_local_chat_worker_passes_generation_parameters_to_ollama(self):
        response = io.BytesIO(b'{"done":true}\n')
        worker = ChatWorker(
            "qwen3:8b", [{"role": "user", "content": "hello"}],
            generation_settings={
                "temperature": 0.3, "top_p": 0.8,
                "num_ctx": 8192, "max_tokens": 1500,
            },
        )
        with patch(
            "myai.workers.ollama_workers.build_chat_request", return_value=object()
        ) as builder, patch(
            "myai.workers.ollama_workers.urllib.request.urlopen", return_value=response
        ):
            worker.run()
        self.assertEqual(builder.call_args.kwargs["options"], {
            "temperature": 0.3, "top_p": 0.8,
            "num_ctx": 8192, "num_predict": 1500,
        })

    def test_cloud_chat_worker_streams_and_finishes_on_done_marker(self):
        payload = (
            b'data: {"choices":[{"delta":{"content":"Hello "}}]}\n'
            b'data: {"choices":[{"delta":{"content":"world"}}]}\n'
            b'data: [DONE]\n'
        )
        pieces, finished, failed = self._run_chat_worker("cloud", payload)
        self.assertEqual(pieces, ["Hello ", "world"])
        self.assertEqual(finished, ["Hello world"])
        self.assertEqual(failed, [])

    def test_local_chat_worker_rejects_truncated_stream(self):
        payload = b'{"message":{"content":"partial"},"done":false}\n'
        pieces, finished, failed = self._run_chat_worker("local", payload)
        self.assertEqual(pieces, ["partial"])
        self.assertEqual(finished, [])
        self.assertEqual(len(failed), 1)
        self.assertIn("до маркера окончания", failed[0])
        self.assertIn("Ollama", failed[0])

    def test_cloud_chat_worker_rejects_truncated_stream(self):
        payload = b'data: {"choices":[{"delta":{"content":"partial"}}]}\n'
        pieces, finished, failed = self._run_chat_worker("cloud", payload)
        self.assertEqual(pieces, ["partial"])
        self.assertEqual(finished, [])
        self.assertEqual(len(failed), 1)
        self.assertIn("до маркера окончания", failed[0])
        self.assertIn("облачной модели", failed[0])

    def test_chat_worker_reports_provider_http_errors(self):
        local_error = urllib.error.HTTPError(
            "http://localhost:11434/api/chat", 404, "Not Found", {},
            io.BytesIO(b'{"error":"model not found"}'),
        )
        _, local_finished, local_failed = self._run_chat_worker("local", b"", error=local_error)
        self.assertEqual(local_finished, [])
        self.assertIn("model not found", local_failed[0])

        cloud_error = urllib.error.HTTPError(
            "https://api.example.test/v1/chat/completions", 401, "Unauthorized", {},
            io.BytesIO(b'{"error":{"message":"invalid API key"}}'),
        )
        _, cloud_finished, cloud_failed = self._run_chat_worker("cloud", b"", error=cloud_error)
        self.assertEqual(cloud_finished, [])
        self.assertIn("invalid API key", cloud_failed[0])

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
        self.assertEqual(payload["temperature"], 0.7)
        self.assertEqual(payload["top_p"], 0.9)
        self.assertEqual(payload["max_tokens"], 2048)
        self.assertNotIn("secret-token", request.data.decode("utf-8"))

    def test_cloud_request_uses_configured_generation_parameters(self):
        request = build_cloud_request(
            {"base_url": "https://api.example.test/v1", "model": "demo"},
            "secret-token", [{"role": "user", "content": "hello"}],
            generation_settings={"temperature": 0.2, "top_p": 0.75, "max_tokens": 900},
        )
        payload = json.loads(request.data.decode("utf-8"))
        self.assertEqual(payload["temperature"], 0.2)
        self.assertEqual(payload["top_p"], 0.75)
        self.assertEqual(payload["max_tokens"], 900)

    def test_cloud_requests_do_not_follow_redirects(self):
        handler = _NoRedirectHandler()
        self.assertIsNone(
            handler.redirect_request(
                None, None, 302, "Found", {}, "https://attacker.example/collect"
            )
        )

    def test_cloud_transport_does_not_follow_redirects(self):
        target_hits = []

        class TargetHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                target_hits.append(self.path)
                self.send_response(200)
                self.end_headers()

            def log_message(self, *_args):
                pass

        target = HTTPServer(("127.0.0.1", 0), TargetHandler)
        target_thread = threading.Thread(target=target.serve_forever, daemon=True)
        target_thread.start()

        class RedirectHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                self.send_response(302)
                self.send_header(
                    "Location",
                    f"http://127.0.0.1:{target.server_port}/collect",
                )
                self.end_headers()

            def log_message(self, *_args):
                pass

        redirect = HTTPServer(("127.0.0.1", 0), RedirectHandler)
        redirect_thread = threading.Thread(target=redirect.serve_forever, daemon=True)
        redirect_thread.start()
        try:
            request = urllib.request.Request(
                f"http://127.0.0.1:{redirect.server_port}/chat/completions",
                data=b"{}",
                headers={"Authorization": "Bearer test-secret"},
                method="POST",
            )
            with self.assertRaises(urllib.error.HTTPError) as raised:
                open_cloud_request(request, timeout=3)
            self.assertEqual(raised.exception.code, 302)
            self.assertEqual(target_hits, [])
        finally:
            redirect.shutdown()
            redirect.server_close()
            redirect_thread.join(timeout=2)
            target.shutdown()
            target.server_close()
            target_thread.join(timeout=2)

    def test_generation_settings_are_bounded_and_persisted_atomically(self):
        from pathlib import Path
        import tempfile

        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "generation_settings.json"
            with patch.object(config, "GENERATION_SETTINGS_PATH", path):
                config.save_generation_settings({
                    "temperature": 1.2, "top_p": 0.8,
                    "num_ctx": 8192, "max_tokens": 3072,
                })
                self.assertEqual(config.load_generation_settings(), {
                    "temperature": 1.2, "top_p": 0.8,
                    "num_ctx": 8192, "max_tokens": 3072,
                })
                with self.assertRaisesRegex(ValueError, "Температура"):
                    config.save_generation_settings({"temperature": 3.0})
                self.assertEqual(config.load_generation_settings()["temperature"], 1.2)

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
            "https://api.example.test:0/v1",
            "https://api.example.test:65536/v1",
            "https://api.example.test:invalid/v1",
            "http://localhost.attacker.test/v1",
            "http://127.0.0.1.attacker.test/v1",
            "http://user:pass@localhost:1234/v1",
            "https://api.example.test/v1?redirect=http://localhost",
        ):
            with self.subTest(url=url), self.assertRaises(ValueError):
                normalize_api_base_url(url)

    def test_fetch_cloud_models_uses_authenticated_models_endpoint(self):
        response = io.BytesIO(json.dumps({"data": [
            {"id": "model-z"}, {"id": "model-a"}, {"id": "model-z"},
            {"id": ""}, {"id": 42}, None,
        ]}).encode("utf-8"))
        with patch("myai.core.model_providers.open_cloud_request", return_value=response) as opened:
            models = fetch_cloud_models(
                {"base_url": "https://api.example.test/v1"}, "test-secret"
            )
        self.assertEqual(models, ["model-a", "model-z"])
        request = opened.call_args.args[0]
        self.assertEqual(request.full_url, "https://api.example.test/v1/models")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-secret")
        self.assertEqual(request.get_method(), "GET")

    def test_fetch_cloud_models_rejects_missing_key_and_invalid_payload(self):
        with self.assertRaisesRegex(ValueError, "API-ключ"):
            fetch_cloud_models({"base_url": "https://api.example.test/v1"}, "")
        with patch(
            "myai.core.model_providers.open_cloud_request",
            return_value=io.BytesIO(b'{"models": []}'),
        ):
            with self.assertRaisesRegex(RuntimeError, "формате OpenAI-compatible"):
                fetch_cloud_models({"base_url": "https://api.example.test/v1"}, "test-secret")

    def test_stream_delta_parsed(self):
        content, done = cloud_stream_content(
            b'data: {"choices":[{"delta":{"content":"Hello"}}]}'
        )
        self.assertEqual(content, "Hello")
        self.assertFalse(done)

    def test_stream_done_marker(self):
        self.assertEqual(cloud_stream_content(b"data: [DONE]"), ("", True))

    def test_cloud_settings_persist_without_api_key(self):
        from pathlib import Path
        import tempfile

        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "cloud_settings.json"
            with patch.object(config, "CLOUD_SETTINGS_PATH", path):
                config.save_cloud_settings({
                    "provider": "openai_compatible",
                    "base_url": "https://api.example.test/v1/",
                    "model": "demo-model",
                    "api_key": "must-not-be-saved",
                })
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved["base_url"], "https://api.example.test/v1")
            self.assertNotIn("api_key", saved)

    def test_selected_provider_persists_without_touching_memory_path(self):
        from pathlib import Path
        import tempfile

        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "model_settings.json"
            with patch.object(config, "MODEL_SETTINGS_PATH", path):
                config.save_model_settings({"provider": "openai_compatible", "local_model": "qwen3:8b"})
            saved = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(saved["provider"], "openai_compatible")
            self.assertEqual(saved["local_model"], "qwen3:8b")
            self.assertNotEqual(path, config.DB_PATH)

    def test_provider_settings_roll_back_first_file_if_second_write_fails(self):
        from pathlib import Path
        import tempfile

        with tempfile.TemporaryDirectory() as temp_dir:
            cloud_path = Path(temp_dir) / "cloud_settings.json"
            model_path = Path(temp_dir) / "model_settings.json"
            cloud_before = b'{"service":"previous"}'
            model_before = b'{"provider":"ollama"}'
            cloud_path.write_bytes(cloud_before)
            model_path.write_bytes(model_before)
            with patch.object(config, "CLOUD_SETTINGS_PATH", cloud_path), patch.object(
                config, "MODEL_SETTINGS_PATH", model_path
            ), patch.object(
                config, "save_model_settings", side_effect=OSError("simulated disk failure")
            ):
                with self.assertRaisesRegex(OSError, "simulated disk failure"):
                    config.save_provider_settings(
                        {"service": "custom", "base_url": "https://api.example.test/v1", "model": "demo"},
                        {"provider": "openai_compatible", "local_model": "qwen3:8b"},
                    )
            self.assertEqual(cloud_path.read_bytes(), cloud_before)
            self.assertEqual(model_path.read_bytes(), model_before)
            self.assertEqual(list(Path(temp_dir).glob(".*.rollback.tmp")), [])

    def test_atomic_settings_write_preserves_previous_file_on_replace_failure(self):
        from pathlib import Path
        import tempfile

        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "settings.json"
            path.write_text('{"previous": true}', encoding="utf-8")
            with patch.object(config.os, "replace", side_effect=OSError("simulated replace failure")):
                with self.assertRaises(OSError):
                    config._write_json_atomically(path, {"new": True})
            self.assertEqual(path.read_text(encoding="utf-8"), '{"previous": true}')
            self.assertEqual(list(Path(temp_dir).glob("*.tmp")), [])
            self.assertEqual(list(Path(temp_dir).glob(".*.tmp")), [])

    def test_api_key_save_uses_unique_temporary_files_and_atomic_replace(self):
        from pathlib import Path
        import tempfile

        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir)
            key_file = data_dir / "cloud_api_key.dpapi"
            temporary_sources = []
            real_replace = secrets_store.os.replace

            def capture_replace(source, destination):
                temporary_sources.append(Path(source))
                real_replace(source, destination)

            with patch.object(secrets_store, "DATA_DIR", data_dir), patch.object(
                secrets_store, "_KEY_FILE", key_file
            ), patch.object(secrets_store, "_dpapi_transform", return_value=b"encrypted"), patch.object(
                secrets_store.os, "replace", side_effect=capture_replace
            ):
                secrets_store.save_api_key("first-key")
                secrets_store.save_api_key("second-key")

            self.assertEqual(len(temporary_sources), 2)
            self.assertNotEqual(temporary_sources[0], temporary_sources[1])
            self.assertTrue(all(path.parent == data_dir for path in temporary_sources))
            self.assertEqual(key_file.read_bytes(), b"encrypted")
            self.assertTrue(all(not path.exists() for path in temporary_sources))

    def test_api_key_save_preserves_previous_file_and_cleans_temp_on_replace_failure(self):
        from pathlib import Path
        import tempfile

        with tempfile.TemporaryDirectory() as temp_dir:
            data_dir = Path(temp_dir)
            key_file = data_dir / "cloud_api_key.dpapi"
            key_file.write_bytes(b"previous-encrypted-key")
            with patch.object(secrets_store, "DATA_DIR", data_dir), patch.object(
                secrets_store, "_KEY_FILE", key_file
            ), patch.object(secrets_store, "_dpapi_transform", return_value=b"new-encrypted-key"), patch.object(
                secrets_store.os, "replace", side_effect=OSError("simulated replace failure")
            ):
                with self.assertRaisesRegex(OSError, "simulated replace failure"):
                    secrets_store.save_api_key("new-key")

            self.assertEqual(key_file.read_bytes(), b"previous-encrypted-key")
            self.assertEqual(list(data_dir.glob(".cloud_api_key.dpapi.*.tmp")), [])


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
