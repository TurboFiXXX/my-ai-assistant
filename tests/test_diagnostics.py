"""Тесты безопасной системной диагностики и фонового воркера."""

import json
import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from myai.core import diagnostics
from myai.workers.diagnostics_worker import DiagnosticsWorker


class FakeResponse:
    status = 200

    def __init__(self, payload):
        self.payload = payload

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self):
        return json.dumps(self.payload).encode("utf-8")


def create_database(path):
    connection = sqlite3.connect(path)
    connection.executescript(
        """
        CREATE TABLE conversations (
            id TEXT PRIMARY KEY, title TEXT NOT NULL,
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        );
        CREATE TABLE messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            conversation_id TEXT NOT NULL, role TEXT NOT NULL,
            content TEXT NOT NULL, created_at TEXT NOT NULL
        );
        CREATE TABLE long_term_memory (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category TEXT NOT NULL, content TEXT NOT NULL UNIQUE,
            source TEXT NOT NULL, created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );
        """
    )
    connection.commit()
    connection.close()


class DiagnosticsCoreTests(unittest.TestCase):
    def test_ollama_api_available(self):
        with patch.object(
            diagnostics.urllib.request,
            "urlopen",
            return_value=FakeResponse({"models": [{"name": "qwen3:8b"}]}),
        ):
            result = diagnostics.check_ollama("http://localhost:11434")
        self.assertEqual(result["status"], "OK")

    def test_ollama_unavailable(self):
        with patch.object(
            diagnostics.urllib.request,
            "urlopen",
            side_effect=OSError("connection refused"),
        ):
            result = diagnostics.check_ollama("http://localhost:11434")
        self.assertEqual(result["status"], "ERROR")

    def test_selected_model_is_checked_against_api_names(self):
        self.assertEqual(
            diagnostics.check_model("qwen3:8b", {"qwen3:8b"})["status"],
            "OK",
        )
        self.assertEqual(
            diagnostics.check_model("qwen3:8b", {"mistral"})["status"],
            "ERROR",
        )
        self.assertEqual(
            diagnostics.check_model("", set())["status"],
            "WARNING",
        )
        self.assertEqual(
            diagnostics.check_model("qwen3:8b", None)["status"],
            "WARNING",
        )

    def test_sqlite_check_does_not_change_database_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "assistant_memory.db"
            create_database(path)
            before = path.read_bytes()

            result = diagnostics.check_sqlite(path)

            self.assertEqual(result["status"], "OK")
            self.assertEqual(path.read_bytes(), before)

    def test_sqlite_missing_file_is_error(self):
        with tempfile.TemporaryDirectory() as directory:
            result = diagnostics.check_sqlite(Path(directory) / "missing.db")
        self.assertEqual(result["status"], "ERROR")

    def test_appdata_and_data_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / "MyAIAssistant"
            data.mkdir()
            result = diagnostics.check_appdata(root, data)
        self.assertEqual(result["status"], "OK")

    def test_missing_data_directory_is_warning(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            result = diagnostics.check_appdata(root, root / "missing")
        self.assertEqual(result["status"], "WARNING")

    def test_disk_space_reports_free_megabytes(self):
        with tempfile.TemporaryDirectory() as directory:
            result = diagnostics.check_disk_space(directory)
        self.assertEqual(result["status"], "OK")
        self.assertIn("МБ", result["description"])

    def test_report_contains_statuses_and_recommendations(self):
        report = diagnostics.format_report([
            {"name": "Ollama", "status": "OK", "description": "Доступен", "recommendation": ""},
            {"name": "Модель", "status": "WARNING", "description": "Не выбрана", "recommendation": "Выберите модель"},
            {"name": "SQLite", "status": "ERROR", "description": "Нет базы", "recommendation": "Проверьте путь"},
        ])
        self.assertIn("[OK] Ollama", report)
        self.assertIn("[WARNING] Модель", report)
        self.assertIn("[ERROR] SQLite", report)
        self.assertIn("Проверьте путь", report)

    def test_full_diagnostics_reuses_single_ollama_request(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            data = root / "data"
            app = root / "app"
            data.mkdir()
            app.mkdir()
            db = data / "assistant_memory.db"
            create_database(db)
            response = FakeResponse({"models": [{"name": "custom-model:latest"}]})
            with patch.object(
                diagnostics.urllib.request, "urlopen", return_value=response
            ) as request:
                results = diagnostics.run_diagnostics(
                    "http://localhost:11434", "custom-model:latest",
                    db, root, data, app,
                )
            self.assertEqual(request.call_count, 1)
            self.assertEqual(results[0]["status"], "OK")
            self.assertEqual(results[1]["status"], "OK")
            self.assertEqual(len(results), 7)


class DiagnosticsWorkerTests(unittest.TestCase):
    def test_worker_emits_completed_results(self):
        expected = [{"name": "Ollama", "status": "OK", "description": "Доступен", "recommendation": ""}]
        worker = DiagnosticsWorker(
            ollama_url="http://localhost:11434",
            selected_model="custom-model",
            db_path="memory.db",
            appdata_dir="profile",
            data_dir="profile/MyAIAssistant",
            app_dir="application",
        )
        received = []
        worker.completed.connect(received.append)

        with patch(
            "myai.workers.diagnostics_worker.run_diagnostics",
            return_value=expected,
        ):
            worker.run()

        self.assertEqual(received, [expected])

    def test_worker_emits_failure_signal(self):
        worker = DiagnosticsWorker(
            ollama_url="http://localhost:11434",
            selected_model="custom-model",
            db_path="memory.db",
            appdata_dir="profile",
            data_dir="profile/MyAIAssistant",
            app_dir="application",
        )
        errors = []
        worker.failed.connect(errors.append)

        with patch(
            "myai.workers.diagnostics_worker.run_diagnostics",
            side_effect=RuntimeError("diagnostic failure"),
        ):
            worker.run()

        self.assertEqual(len(errors), 1)
        self.assertIn("diagnostic failure", errors[0])


if __name__ == "__main__":
    unittest.main()
