"""Интеграционная проверка совместимости с установленной версией 5.1.1.

Проверяется не «похожесть кода», а реальный interoperable-контракт:
схема SQLite, пользовательские данные, настройки, контекст промпта,
резервные копии в обе стороны, обновлятор и пути сборки Inno Setup.
"""

import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
PROBE = ROOT / "tests" / "_compat_probe.py"
REAL_DATA_DIR = Path(os.environ.get("APPDATA", Path.home() / "AppData" / "Roaming")) / "MyAIAssistant"
LEGACY_SOURCE = ROOT / "my_ai_assistant_v5_1_1_test.py"
DATA_FILES = (
    "assistant_memory.db", "voice_settings.json",
    "personality_settings.json", "theme_settings.json",
)
PARITY_KEYS = (
    "conversations", "messages", "memory", "settings",
    "system_prompt", "memory_context", "history_context", "backup_names",
)


def make_sandbox(from_real=True):
    """Создаёт изолированный APPDATA; при from_real копирует реальные данные 5.1.1."""
    tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
    root = Path(tmp.name)
    appdata = root / "AppData"
    data = appdata / "MyAIAssistant"
    data.mkdir(parents=True)
    if from_real and REAL_DATA_DIR.is_dir():
        for name in DATA_FILES:
            src = REAL_DATA_DIR / name
            if src.is_file():
                shutil.copy2(src, data / name)
        files_src = REAL_DATA_DIR / "Files"
        if files_src.is_dir():
            shutil.copytree(files_src, data / "Files", dirs_exist_ok=True)
    return tmp, appdata, data


def run_probe(mode, appdata, extra_args=()):
    env = dict(os.environ)
    env["APPDATA"] = str(appdata)
    env["QT_QPA_PLATFORM"] = "offscreen"
    env["PYTHONIOENCODING"] = "utf-8"
    env["PYTHONPATH"] = str(ROOT) + os.pathsep + env.get("PYTHONPATH", "")
    completed = subprocess.run(
        [sys.executable, str(PROBE), "--mode", mode, *extra_args],
        cwd=str(ROOT), env=env, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=180,
    )
    if completed.returncode != 0:
        raise AssertionError(
            f"Проба {mode} упала (код {completed.returncode}):\n"
            f"stdout: {completed.stdout[-1500:]}\nstderr: {completed.stderr[-1500:]}"
        )
    lines = [line for line in completed.stdout.splitlines() if line.startswith("{")]
    if not lines:
        raise AssertionError(f"Проба {mode} не вернула JSON:\n{completed.stdout[-1500:]}")
    return json.loads(lines[-1])


class Compatibility511Tests(unittest.TestCase):
    @unittest.skipUnless(LEGACY_SOURCE.is_file(), "Нет исходного файла 5.1.1 для прямой проверки схемы")
    def test_schema_created_by_511_is_identical_for_tables(self):
        tmp, appdata, data = make_sandbox(from_real=False)
        try:
            legacy_db = data / "assistant_memory.db"
            import importlib.util
            spec = importlib.util.spec_from_file_location(
                "legacy511_schema", ROOT / "my_ai_assistant_v5_1_1_test.py"
            )
            legacy = importlib.util.module_from_spec(spec)
            with patch.dict(os.environ, {"APPDATA": str(appdata)}):
                spec.loader.exec_module(legacy)

            class LegacyStub:
                @staticmethod
                def db():
                    return sqlite3.connect(str(legacy_db))

            legacy.MainWindow.init_db(LegacyStub())

            from myai.core.database import Database
            Database(str(legacy_db))  # открывает и дополняет схему новым индексом

            con = sqlite3.connect(str(legacy_db))
            try:
                tables = {
                    name: sql for name, sql in con.execute(
                        "SELECT name, sql FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
                    )
                }
                columns = {
                    name: con.execute(f"PRAGMA table_info({name})").fetchall()
                    for name in tables
                }
                journal_mode = con.execute("PRAGMA journal_mode").fetchone()[0]
            finally:
                con.close()
            self.assertEqual(
                set(tables),
                {"conversations", "messages", "long_term_memory"},
            )
            self.assertEqual(
                "CREATE TABLE conversations",
                tables["conversations"].split("(")[0].strip(),
            )
            self.assertEqual(str(journal_mode).casefold(), "delete")
            self.assertEqual(
                [c[1] for c in columns["conversations"]],
                ["id", "title", "created_at", "updated_at"],
            )
            self.assertEqual(
                [c[1] for c in columns["messages"]],
                ["id", "conversation_id", "role", "content", "created_at"],
            )
            self.assertEqual(
                [c[1] for c in columns["long_term_memory"]],
                ["id", "category", "content", "source", "created_at", "updated_at"],
            )
            # content остаётся UNIQUE, как в 5.1.1.
            self.assertIn("UNIQUE", tables["long_term_memory"])
        finally:
            tmp.cleanup()

    @unittest.skipUnless(REAL_DATA_DIR.is_dir() and LEGACY_SOURCE.is_file(), "Нет установленных данных или исходного файла 5.1.1")
    def test_real_user_data_parity_511_vs_modular(self):
        tmp1, app1, _ = make_sandbox(from_real=True)
        tmp2, app2, _ = make_sandbox(from_real=True)
        try:
            old = run_probe("legacy", app1)
            new = run_probe("modular", app2)
            self.assertEqual(old["version"], "5.1.1")
            self.assertEqual(new["version"], "6.0.0-alpha1")
            for key in PARITY_KEYS:
                with self.subTest(key=key):
                    self.assertEqual(old[key], new[key])
        finally:
            tmp1.cleanup()
            tmp2.cleanup()

    @unittest.skipUnless(REAL_DATA_DIR.is_dir() and LEGACY_SOURCE.is_file(), "Нет установленных данных или исходного файла 5.1.1")
    def test_cross_version_backup_restore(self):
        tmp_old, app_old, _ = make_sandbox(from_real=True)
        tmp_new, app_new, _ = make_sandbox(from_real=True)
        try:
            old_backup = run_probe("legacy", app_old)
            new_backup = run_probe("modular", app_new)

            # Архив 5.1.1 восстанавливается модульной версией
            tmp_r1, app_r1, _ = make_sandbox(from_real=False)
            tmp_r2, app_r2, _ = make_sandbox(from_real=False)
            try:
                r1 = run_probe("modular", app_r1, ("--restore", old_backup["backup_path"]))
                r2 = run_probe("legacy", app_r2, ("--restore", new_backup["backup_path"]))
                self.assertTrue(r1["restored"])
                self.assertTrue(r2["restored"])

                after_modular = run_probe("modular", app_r1)
                after_legacy = run_probe("legacy", app_r2)
                for key in ("conversations", "messages", "memory", "settings"):
                    with self.subTest(key=key, direction="511->modular"):
                        self.assertEqual(old_backup[key], after_modular[key])
                    with self.subTest(key=key, direction="modular->511"):
                        self.assertEqual(new_backup[key], after_legacy[key])
            finally:
                tmp_r1.cleanup()
                tmp_r2.cleanup()
        finally:
            tmp_old.cleanup()
            tmp_new.cleanup()

    def test_updater_version_semantics_and_asset_format(self):
        from myai.core.updater import check_latest_release
        from myai.version import version_tuple

        self.assertLess(version_tuple("5.1.1"), version_tuple("6.0.0-alpha1"))
        self.assertLess(version_tuple("6.0.0-alpha1"), version_tuple("6.0.0"))
        payload = json.dumps({
            "tag_name": "5.1.1",
            "name": "My AI Assistant 5.1.1",
            "html_url": "https://github.com/TurboFiXXX/my-ai-assistant/releases/tag/5.1.1",
            "draft": False, "prerelease": False,
            "assets": [
                {"name": "MyAIAssistant_Setup_5.1.1.exe",
                 "browser_download_url": "https://example.com/setup.exe", "size": 100},
                {"name": "MyAIAssistant_Setup_5.1.1.exe.sha256",
                 "browser_download_url": "https://example.com/setup.exe.sha256", "size": 64},
            ],
        }).encode("utf-8")

        class FakeResponse:
            def read(self): return payload
            def __enter__(self): return self
            def __exit__(self, *args): return False

        with patch("myai.core.updater.urllib.request.urlopen", return_value=FakeResponse()):
            release = check_latest_release()
        self.assertEqual(release["tag"], "5.1.1")
        self.assertLessEqual(version_tuple(release["tag"]), version_tuple("6.0.0-alpha1"))

    def test_installer_and_build_paths_match_current_version(self):
        iss = (ROOT / "installer" / "MyAIAssistant.iss").read_text(encoding="utf-8")
        spec = (ROOT / "MyAIAssistant_v5_2_0_modular.spec").read_text(encoding="utf-8")
        self.assertIn('#define MyAppExeName "MyAIAssistant.exe"', iss)
        self.assertIn('{{B1A74F2C-9C3E-4E4C-9C1D-4C4E4C9A4900}', iss)
        from myai.version import APP_VERSION
        slug = APP_VERSION.replace(".", "_").replace("-", "_")
        self.assertIn(rf"..\dist_{slug}\MyAIAssistant\*", iss)
        self.assertIn(f"MyAIAssistant_Setup_{APP_VERSION}", iss)
        self.assertIn("name='MyAIAssistant'", spec)
        self.assertIn("name='MyAIAssistant'", spec.split("coll = COLLECT")[1])
        self.assertIn("assets/alex.ico", spec)
        self.assertIn("my_ai_assistant_v5_2_0_modular.py", spec)


if __name__ == "__main__":
    unittest.main()
