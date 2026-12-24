"""Вспомогательный зонд: запускает 5.1.1 или модульную версию на одной копии данных.

Используется из test_compatibility_511.py в отдельных процессах, чтобы
module-level пути (APPDATA/DATA_DIR) и Qt не конфликтовали.
"""

import argparse
import faulthandler
import gc
import importlib.util
import json
import sqlite3
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.stdout.reconfigure(encoding="utf-8")
faulthandler.dump_traceback_later(60, exit=True)


def load_legacy():
    spec = importlib.util.spec_from_file_location("legacy511", ROOT / "my_ai_assistant_v5_1_1_test.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def normalize_escapes(text):
    """Приводит литеральные \\n из 5.1.1 к настоящим переводам строк."""
    return text.replace(r"\n", "\n")


def probe_legacy(window, legacy):
    with window.db() as db:
        conversations = db.execute("SELECT id, title FROM conversations ORDER BY updated_at DESC").fetchall()
        messages = db.execute("SELECT conversation_id, role, content FROM messages ORDER BY id").fetchall()
        memory = db.execute("SELECT category, content, source FROM long_term_memory ORDER BY updated_at DESC, id DESC").fetchall()
    return {
        "conversations": conversations,
        "messages": messages,
        "memory": memory,
        "settings": {
            "voice": legacy.load_voice_settings(),
            "personality": legacy.load_personality_settings(),
            "theme": legacy.load_theme_setting(),
        },
        "system_prompt": normalize_escapes(legacy.build_system_prompt(window.personality)),
        "memory_context": normalize_escapes(
            window.memory_context("как подключить ESP32 и Home Assistant?")
        ),
        "history_context": normalize_escapes(
            window.history_context("ESP32")
        ),
    }


def probe_modular(window, mod):
    db = window.database
    conversations = db.get_conversations()
    # Порядок id, как в запросе 5.1.1.
    with db.connect() as con:
        messages = con.execute("SELECT conversation_id, role, content FROM messages ORDER BY id").fetchall()
    memory = [
        (r["category"], r["content"], r["source"])
        for r in db.get_memory_rows()
    ]
    from myai.core.memory import history_context, memory_context
    return {
        "conversations": conversations,
        "messages": messages,
        "memory": memory,
        "settings": {
            "voice": mod.load_voice_settings(),
            "personality": mod.load_personality_settings(),
            "theme": mod.load_theme_setting(),
        },
        "system_prompt": mod.build_system_prompt(window.personality),
        "memory_context": memory_context(db.get_memory_rows(), "как подключить ESP32 и Home Assistant?"),
        "history_context": history_context(db, "ESP32"),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--mode", choices=("legacy", "modular"), required=True)
    parser.add_argument("--restore", default=None, help="Восстановить архив_methods вместо снимка")
    args = parser.parse_args()

    from PySide6.QtWidgets import QApplication
    app = QApplication([])

    if args.mode == "legacy":
        legacy = load_legacy()
        window = legacy.MainWindow()
        if args.restore:
            from PySide6.QtWidgets import QMessageBox
            # В 5.1.1 with self.db() не закрывает sqlite3.Connection; на Windows
            # эти дескрипторы блокируют os.replace() при восстановлении.
            # Закрываем их, чтобы проверить именно совместимость формата архива.
            gc.collect()
            db_target = str(legacy.DATA_DIR / "assistant_memory.db").casefold()
            for obj in gc.get_objects():
                if isinstance(obj, sqlite3.Connection):
                    try:
                        rows = obj.execute("PRAGMA database_list").fetchall()
                    except Exception:
                        continue
                    if any(str(r[2] or "").casefold() == db_target for r in rows):
                        obj.close()
            restore_error = []
            QMessageBox.question = staticmethod(lambda *a, **kw: QMessageBox.Yes)
            QMessageBox.information = staticmethod(lambda *a, **kw: QMessageBox.Ok)
            QMessageBox.critical = staticmethod(
                lambda *a, **kw: restore_error.append(a[-1] if len(a) > 1 else str(kw))
            )
            window._restore_data_backup(args.restore)
            print(json.dumps({"restored": not restore_error, "restore_error": restore_error}, ensure_ascii=False))
            window.close()
            return
        result = probe_legacy(window, legacy)
        backup_path = window._create_data_backup(quiet=True)
        with zipfile.ZipFile(backup_path) as archive:
            result["backup_names"] = sorted(archive.namelist())
        result["backup_path"] = str(backup_path)
        result["version"] = legacy.APP_VERSION
        window.close()
    else:
        import myai.config as mod_config
        import myai.ui.main_window as mod_ui
        window = mod_ui.MainWindow()
        if args.restore:
            from myai.core.backup import restore_data_backup, validate_backup_archive
            validate_backup_archive(args.restore)
            restore_data_backup(args.restore)
            print(json.dumps({"restored": True}, ensure_ascii=False))
            window.close()
            return
        result = probe_modular(window, mod_config)
        from myai.core.backup import create_data_backup
        backup_path = create_data_backup()
        with zipfile.ZipFile(backup_path) as archive:
            result["backup_names"] = sorted(archive.namelist())
        result["backup_path"] = str(backup_path)
        result["version"] = mod_config.APP_VERSION
        window.close()

    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
