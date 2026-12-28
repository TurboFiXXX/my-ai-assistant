"""Базовые тесты чистых модулей My AI Assistant (без зависимости от Qt)."""

import hashlib
import json
import os
import sqlite3
import tempfile
import unittest
import zipfile
import urllib.error
from pathlib import Path
from unittest.mock import patch

from myai import capabilities, config
from myai.core import backup, database, documents, file_commands, memory, ollama, text_utils, chat_export, chat_archive
from myai.core.updater import check_latest_release, download_release
from myai.ui.styles import markdown_stylesheet, palette
from myai.version import version_tuple


class VersionTests(unittest.TestCase):
    def test_prerelease_older_than_stable_same_number(self):
        self.assertLess(version_tuple("5.2.0-alpha1"), version_tuple("5.2.0"))

    def test_alpha_newer_than_previous_stable(self):
        self.assertGreater(version_tuple("5.2.0-alpha1"), version_tuple("5.1.1"))

    def test_invalid_version(self):
        with self.assertRaises(ValueError):
            version_tuple("неверсия")


class CapabilityTests(unittest.TestCase):
    def test_summary_instead_of_full_profile(self):
        answer = capabilities.capability_question_response("что ты умеешь?")
        self.assertIsNotNone(answer)
        self.assertLess(len(answer), 800)
        self.assertIn("Возможности", answer)

    def test_home_assistant_scope_is_explicit(self):
        answer = capabilities.capability_question_response("умеешь ли ты работать с home assistant?")
        self.assertIn("Home Assistant", answer)
        self.assertIn("подтверждения", answer)
        self.assertIn("из чата", answer)
        self.assertIn("Подключения к MQTT", capabilities.capability_question_response("можешь ли ты работать с mqtt?"))

    def test_run_commands_unavailable(self):
        answer = capabilities.capability_question_response("умеешь ли ты запускать программы?")
        self.assertIn("Не", answer)

    def test_create_file_available_with_confirmation(self):
        answer = capabilities.capability_question_response("можешь ли ты создать файл?")
        self.assertIn("окне проверки", answer)

    def test_ordinary_message_returns_none(self):
        self.assertIsNone(capabilities.capability_question_response("объясни квантовые вычисления"))


class PromptTests(unittest.TestCase):
    def test_no_literal_backslash_n(self):
        prompt = config.build_system_prompt(config.DEFAULT_PERSONALITY)
        self.assertNotIn(r"\n", prompt)
        self.assertIn("\n\n", prompt)
        self.assertIn(config.DEFAULT_PERSONALITY["name"], prompt)
        self.assertIn(capabilities.CAPABILITY_PROFILE.strip(), prompt)


class TextUtilsTests(unittest.TestCase):
    def test_normalize_and_similarity(self):
        self.assertEqual(text_utils.normalize_memory_text("  Меня зовут, Миша! "), "меня зовут миша")
        self.assertEqual(text_utils.memory_similarity("привет мир", "привет мир!"), 1.0)
        self.assertEqual(text_utils.memory_similarity("привет", ""), 0.0)

    def test_code_blocks(self):
        text = "Вот код:\n```python\nprint(1)\n```\nи ещё:\n```\nhello\n```"
        blocks = text_utils.extract_code_blocks(text)
        self.assertEqual(len(blocks), 2)
        self.assertEqual(blocks[0], ("python", "print(1)\n"))
        self.assertEqual(text_utils.strip_outer_code_fence("```python\nprint(1)\n```"), "print(1)")
        self.assertEqual(text_utils.strip_outer_code_fence("преамбула\n```py\nx=1\n```"), "преамбула\n```py\nx=1\n```")


class DocumentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_extract_text_and_csv(self):
        txt = self.dir / "note.txt"
        txt.write_text("Привет, мир!", encoding="utf-8")
        self.assertEqual(documents.extract_document_text(txt), "Привет, мир!")

        csv_path = self.dir / "table.csv"
        csv_path.write_bytes("\ufeffИмя,Возраст\nАня,30\n".encode("utf-8"))
        self.assertIn("Имя | Возраст", documents.extract_document_text(csv_path))
        self.assertIn("Аня | 30", documents.extract_document_text(csv_path))

    def test_unsupported_format(self):
        bad = self.dir / "image.png"
        bad.write_bytes(b"\x89PNG")
        with self.assertRaises(ValueError):
            documents.extract_document_text(bad)

    def test_list_directory_filters_before_limit(self):
        for i in range(25):
            (self.dir / f"file_{i:02d}.txt").write_text("x", encoding="utf-8")
        found = documents.list_directory(self.dir, max_entries=3, name_filter="file_2")
        self.assertEqual([p.name for p in found], ["file_20.txt", "file_21.txt", "file_22.txt"])

    def test_write_new_and_backup(self):
        target = self.dir / "data.txt"
        documents.write_new_text_file(target, "версия 1")
        self.assertEqual(target.read_text(encoding="utf-8"), "версия 1")
        with self.assertRaises(FileExistsError):
            documents.write_new_text_file(target, "другая")

        backup_path = documents.update_text_file_with_backup(target, "версия 2")
        self.assertEqual(backup_path.read_text(encoding="utf-8"), "версия 1")
        self.assertEqual(target.read_text(encoding="utf-8"), "версия 2")
        with self.assertRaises(FileExistsError):
            documents.update_text_file_with_backup(target, "версия 3")


    def test_update_failure_keeps_original_and_backup(self):
        target = self.dir / "atomic.txt"
        target.write_text("исходный текст", encoding="utf-8")
        with patch("myai.core.documents.os.replace", side_effect=OSError("ошибка замены")):
            with self.assertRaisesRegex(OSError, "ошибка замены"):
                documents.update_text_file_with_backup(target, "новый текст")

        self.assertEqual(target.read_text(encoding="utf-8"), "исходный текст")
        self.assertEqual(target.with_name("atomic.txt.bak").read_text(encoding="utf-8"), "исходный текст")
        self.assertEqual(list(self.dir.glob(".atomic.txt.*.tmp")), [])

    def test_update_rejects_symbolic_link(self):
        target = self.dir / "real.txt"
        target.write_text("исходник", encoding="utf-8")
        link = self.dir / "link.txt"
        try:
            link.symlink_to(target)
        except (OSError, NotImplementedError):
            self.skipTest("Создание символических ссылок недоступно в этой среде")
        with self.assertRaises(ValueError):
            documents.update_text_file_with_backup(link, "изменение")
        self.assertEqual(target.read_text(encoding="utf-8"), "исходник")


class AttachedDocumentContextTests(unittest.TestCase):
    def test_total_context_is_bounded_and_truncation_is_reported(self):
        items = [
            {"name": "first.txt", "text": "A" * 500},
            {"name": "second.txt", "text": "B" * 500},
        ]
        context, truncated = documents.build_attached_document_context(items, max_chars=300)
        self.assertLessEqual(len(context), 300)
        self.assertEqual(truncated, ["first.txt", "second.txt"])
        self.assertIn("СОДЕРЖИМОЕ СОКРАЩЕНО", context)
        self.assertIn("first.txt", context)
        self.assertIn("second.txt", context)

    def test_small_documents_are_preserved_exactly(self):
        items = [{"name": "note.txt", "text": "Важный текст"}]
        context, truncated = documents.build_attached_document_context(items, max_chars=500)
        self.assertIn("Важный текст", context)
        self.assertEqual(truncated, [])

    def test_empty_attachments(self):
        self.assertEqual(documents.build_attached_document_context([]), ("", []))


class FileCommandTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_create_with_filename_containing_letter_s(self):
        # В старомregex буква 's' была ошибочно исключена из имени файла.
        result = file_commands.parse_chat_file_command(
            "создай файл: подготовь notes_for_system.txt", self.dir
        )
        self.assertEqual(result["action"], "create")
        self.assertEqual(result["path"], self.dir / "notes_for_system.txt")

    def test_edit_command(self):
        target = self.dir / "notes.txt"
        target.write_text("исходник", encoding="utf-8")
        result = file_commands.parse_chat_file_command(
            f"измени файл: {target} | замени слово", self.dir
        )
        self.assertEqual(result["action"], "edit")
        self.assertEqual(result["original"], "исходник")
        self.assertEqual(result["instruction"], "замени слово")

    def test_read_command(self):
        target = self.dir / "notes.md"
        target.write_text("# Заголовок", encoding="utf-8")
        result = file_commands.parse_chat_file_command(f"прочитай файл: {target}", self.dir)
        self.assertEqual(result["action"], "read")
        self.assertEqual(result["content"], "# Заголовок")

    def test_invalid_edit_format_and_ordinary_message(self):
        self.assertEqual(
            file_commands.parse_chat_file_command("измени файл: без разделителя", self.dir)["action"],
            "error",
        )
        self.assertIsNone(file_commands.parse_chat_file_command("расскажи о Python", self.dir))


class DatabaseAndMemoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = database.Database(Path(self.tmp.name) / "test.db")

    def tearDown(self):
        self.tmp.cleanup()

    def test_keeps_rollback_journal_mode_for_511_compatibility(self):
        with self.db.connect() as con:
            mode = con.execute("PRAGMA journal_mode").fetchone()[0]
        self.assertEqual(str(mode).casefold(), "delete")

    def test_conversations_and_messages(self):
        conv_id = self.db.create_conversation()
        self.db.save_message(conv_id, "user", "Привет, это тест ESP32")
        self.assertEqual(self.db.get_conversations()[0][1], "Привет, это тест ESP32")
        self.db.save_message(conv_id, "assistant", "Здравствуйте!")
        self.assertEqual(len(self.db.get_messages(conv_id)), 2)
        # Оба сообщения совпадают по названию чата, содержащему «ESP32».
        self.assertEqual(len(self.db.search_history("ESP32")), 2)
        self.assertEqual({row[0] for row in self.db.search_history("ESP32")}, {conv_id})
        self.db.rename_conversation(conv_id, "Проект")
        self.assertEqual(self.db.get_conversation_title(conv_id), "Проект")
        self.db.delete_conversation(conv_id)
        self.assertEqual(self.db.get_conversations(), [])

    def test_memory_rows_and_auto_upsert(self):
        self.db.insert_memory_ignore("Обо мне", "Меня зовут Миша", "explicit")
        self.db.insert_memory_ignore("Обо мне", "Меня зовут Миша", "explicit")
        self.assertEqual(len(self.db.get_memory_rows()), 1)
        added, refreshed = self.db.upsert_auto_memories([
            {"category": "Проекты", "content": "Проект: умный дом"},
            {"category": "Проекты", "content": "меня зовут, миша!"},
        ])
        self.assertEqual((added, refreshed), (1, 1))
        self.assertEqual(len(self.db.get_memory_rows()), 2)

        rows = self.db.get_memory_rows()
        rows[0]["content"] = "Обновлённый факт"
        self.db.save_memory_rows(rows)
        self.assertEqual(len(self.db.get_memory_rows()), 2)
        self.assertIn("Обновлённый факт", [r["content"] for r in self.db.get_memory_rows()])

    def test_memory_context_and_dedupe(self):
        rows = [
            {"category": "Проекты", "content": "ESP32", "updated_at": "2026-01-01T00:00:00"},
            {"category": "Проекты", "content": "ESP32!", "updated_at": "2026-01-02T00:00:00"},
            {"category": "Обо мне", "content": "Люблю чай", "updated_at": "2026-01-01T00:00:00"},
        ]
        ctx = memory.memory_context(rows, "как подключить esp32?")
        self.assertIn("ESP32", ctx)
        self.assertNotIn(r"\n", ctx)
        deduped, removed = memory.dedupe_memory_rows(rows)
        self.assertEqual(removed, 1)
        self.assertEqual(len(deduped), 2)
        self.assertEqual(deduped[0]["content"], "ESP32!")

    def test_memory_context_does_not_fall_back_to_random_auto_rows(self):
        rows = [
            {"category": "Проекты", "content": "Случайная задача", "source": "auto",
             "updated_at": "2026-01-03T00:00:00"},
            {"category": "Предпочтения", "content": "Предпочитаю тёмную тему", "source": "explicit",
             "updated_at": "2026-01-01T00:00:00"},
        ]
        ctx = memory.memory_context(rows, "что ты помнишь обо мне?")
        self.assertIn("Предпочитаю тёмную тему", ctx)
        self.assertNotIn("Случайная задача", ctx)
        self.assertIn("явно сохранено пользователем", ctx)

    def test_memory_context_marks_auto_rows_as_unverified(self):
        rows = [
            {"category": "Проекты", "content": "Проект Orion", "source": "auto",
             "updated_at": "2026-01-01T00:00:00"},
        ]
        ctx = memory.memory_context(rows, "расскажи про Orion")
        self.assertIn("автоматически извлечено", ctx)
        self.assertIn("не считать подтверждённым", ctx)

    def test_memory_context_returns_empty_when_no_relevant_trusted_memory(self):
        rows = [
            {"category": "Проекты", "content": "Случайная задача", "source": "auto",
             "updated_at": "2026-01-01T00:00:00"},
        ]
        self.assertEqual(memory.memory_context(rows, "что ты помнишь обо мне?"), "")

    def test_explicit_remember(self):
        fact = memory.maybe_remember_explicitly(self.db, "запомни: сервер находится в гараже")
        self.assertEqual(fact, "сервер находится в гараже")
        self.assertEqual(len(self.db.get_memory_rows()), 1)

    def test_history_context_real_newlines(self):
        conv_id = self.db.create_conversation()
        self.db.save_message(conv_id, "user", "Настраиваю MQTT на ESP32")
        ctx = memory.history_context(self.db, "как настроить mqtt?")
        self.assertIn("ESP32", ctx)
        self.assertNotIn(r"\n", ctx)
        self.assertIn("\n", ctx)


class ConversationArchiveTests(unittest.TestCase):
    def test_round_trip_excludes_system_messages_and_database_ids(self):
        raw = chat_archive.export_conversation_archive(
            "  Мой   чат ", [("system", "secret prompt"), ("user", "Привет"), ("assistant", "Здравствуйте")]
        )
        title, messages = chat_archive.parse_conversation_archive(raw)
        self.assertEqual(title, "Мой чат")
        self.assertEqual(messages, [("user", "Привет"), ("assistant", "Здравствуйте")])
        self.assertNotIn("secret prompt", raw)
        self.assertNotIn("conversation_id", raw)

    def test_import_rejects_wrong_format_version_and_system_role(self):
        with self.assertRaisesRegex(ValueError, "не архив чата"):
            chat_archive.parse_conversation_archive('{"messages":[]}')
        with self.assertRaisesRegex(ValueError, "не поддерживается"):
            chat_archive.parse_conversation_archive(
                '{"format":"my-ai-assistant-chat","version":9,"title":"x","messages":[{"role":"user","content":"x"}]}'
            )
        with self.assertRaisesRegex(ValueError, "только сообщения"):
            chat_archive.parse_conversation_archive(
                '{"format":"my-ai-assistant-chat","version":1,"title":"x","messages":[{"role":"system","content":"x"}]}'
            )

    def test_import_rejects_oversized_and_empty_archives(self):
        with self.assertRaisesRegex(ValueError, "слишком большой"):
            chat_archive.parse_conversation_archive(b"x" * (chat_archive.MAX_ARCHIVE_BYTES + 1))
        with self.assertRaisesRegex(ValueError, "от 1 до"):
            chat_archive.parse_conversation_archive(
                '{"format":"my-ai-assistant-chat","version":1,"title":"x","messages":[]}'
            )

    def test_database_import_creates_independent_conversation(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = database.Database(Path(tmp) / "chat.db")
            first = db.create_conversation()
            db.save_message(first, "user", "Исходный чат")
            imported = db.import_conversation("Импорт", [("user", "Привет"), ("assistant", "Ответ")])
            self.assertNotEqual(first, imported)
            self.assertEqual(db.get_conversation_title(imported), "Импорт")
            self.assertEqual(db.get_messages(imported), [("user", "Привет"), ("assistant", "Ответ")])
            self.assertEqual(db.get_messages(first), [("user", "Исходный чат")])


class MemoryBackupTests(unittest.TestCase):
    def test_export_and_parse_round_trip_without_database_ids(self):
        rows = [{"id": 42, "category": "Проекты", "content": "Мой проект", "source": "explicit"}]
        raw = memory.export_memory_backup(rows, exported_at="2026-12-26T10:00:00+00:00")
        restored = memory.parse_memory_backup(raw)
        self.assertEqual(restored[0]["content"], "Мой проект")
        self.assertIsNone(restored[0]["id"])
        self.assertEqual(restored[0]["source"], "auto")

    def test_import_rejects_wrong_format_version_and_oversized_data(self):
        with self.assertRaisesRegex(ValueError, "не резервная копия"):
            memory.parse_memory_backup('{"memories":[]}')
        with self.assertRaisesRegex(ValueError, "не поддерживается"):
            memory.parse_memory_backup('{"format":"my-ai-assistant-memory","version":99,"memories":[]}')
        with self.assertRaisesRegex(ValueError, "слишком большой"):
            memory.parse_memory_backup(b"x" * (memory.MAX_MEMORY_BACKUP_BYTES + 1))

    def test_import_deduplicates_and_sanitizes_source(self):
        raw = '{"format":"my-ai-assistant-memory","version":1,"memories":['
        raw += '{"category":"Проекты","content":" Мой   проект ","source":"explicit"},'
        raw += '{"category":"Дубликат","content":"мой проект","source":"manual"},'
        raw += '{"category":"Тест","content":"Новая запись","source":"unknown"}]}'
        rows = memory.parse_memory_backup(raw)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1]["source"], "auto")

    def test_merge_adds_missing_records_without_overwriting_existing(self):
        existing = [{"id": 7, "category": "Текущая", "content": "Мой проект", "source": "manual"}]
        incoming = [{"category": "Импорт", "content": "мой проект", "source": "explicit"},
                    {"category": "Новая", "content": "Другой факт", "source": "auto"}]
        merged, added = memory.merge_memory_backup(existing, incoming)
        self.assertEqual(added, 1)
        self.assertEqual(merged[0], existing[0])
        self.assertEqual(merged[1]["content"], "Другой факт")


    def test_backup_writer_creates_valid_file_atomically(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "memory.json"
            memory.save_memory_backup(target, [{"category": "Проекты", "content": "Мой проект"}])
            restored = memory.parse_memory_backup(target.read_bytes())
            self.assertEqual(len(restored), 1)
            self.assertEqual(restored[0]["content"], "Мой проект")
            self.assertEqual([p.name for p in Path(folder).iterdir()], ["memory.json"])

class ChatContextTests(unittest.TestCase):
    def test_context_char_budget_reserves_space_for_output_and_safety(self):
        self.assertEqual(memory.context_char_budget(4096, 2048), 4800)
        self.assertEqual(memory.context_char_budget(2048, 2048), 0)
        self.assertEqual(memory.context_char_budget(4096, 512), 8640)

    def test_context_char_budget_caps_large_windows_and_rejects_bad_ratio(self):
        self.assertEqual(
            memory.context_char_budget(32768, 1),
            memory.MAX_TOTAL_REQUEST_CHARS,
        )
        with self.assertRaisesRegex(ValueError, "положительным"):
            memory.context_char_budget(4096, 1024, chars_per_token=0)

    def test_keeps_system_latest_and_recent_messages_within_budget(self):
        messages = [
            {"role": "system", "content": "system prompt"},
            {"role": "user", "content": "old question"},
            {"role": "assistant", "content": "old answer"},
            {"role": "user", "content": "recent question"},
            {"role": "assistant", "content": "recent answer"},
            {"role": "user", "content": "current request"},
        ]
        limited = memory.limit_chat_messages(messages, max_history_chars=30)
        self.assertEqual(limited[0], messages[0])
        self.assertEqual(limited[-1], messages[-1])
        self.assertIn(messages[4], limited)
        self.assertNotIn(messages[1], limited)
        self.assertEqual(len(messages), 6)

    def test_does_not_start_with_orphaned_assistant_message(self):
        messages = [
            {"role": "system", "content": "system"},
            {"role": "user", "content": "question"},
            {"role": "assistant", "content": "answer"},
            {"role": "user", "content": "next"},
        ]
        limited = memory.limit_chat_messages(messages, max_history_chars=100)
        self.assertEqual([m["role"] for m in limited], ["system", "user", "assistant", "user"])
        limited = memory.limit_chat_messages(messages, max_history_chars=5)
        self.assertEqual([m["role"] for m in limited], ["system", "user"])
        self.assertEqual(limited[-1]["content"], "next")

    def test_total_budget_counts_system_and_current_request(self):
        messages = [
            {"role": "system", "content": "S" * 40},
            {"role": "user", "content": "old question"},
            {"role": "assistant", "content": "old answer"},
            {"role": "user", "content": "C" * 50},
        ]
        limited = memory.limit_chat_messages(
            messages, max_history_chars=1000, max_total_chars=100
        )
        self.assertEqual(limited[0]["content"], "S" * 40)
        self.assertEqual(limited[-1]["content"], "C" * 50)
        self.assertEqual(len(limited), 2)
        self.assertLessEqual(
            sum(len(str(item.get("content", ""))) for item in limited), 100
        )

    def test_system_and_latest_can_consume_entire_history_budget(self):
        messages = [
            {"role": "system", "content": "S" * 60},
            {"role": "user", "content": "old question"},
            {"role": "assistant", "content": "old answer"},
            {"role": "user", "content": "C" * 40},
        ]
        limited = memory.limit_chat_messages(messages, max_total_chars=100)
        self.assertEqual([item["content"] for item in limited], ["S" * 60, "C" * 40])

    def test_total_budget_does_not_mutate_source_messages(self):
        messages = [
            {"role": "system", "content": "system plus retrieved memory"},
            {"role": "user", "content": "old" * 30},
            {"role": "assistant", "content": "reply" * 30},
            {"role": "user", "content": "current request"},
        ]
        original = [dict(item) for item in messages]
        memory.limit_chat_messages(messages, max_total_chars=40)
        self.assertEqual(messages, original)

    def test_empty_and_single_message_inputs(self):
        self.assertEqual(memory.limit_chat_messages([]), [])
        only_system = [{"role": "system", "content": "system"}]
        self.assertEqual(memory.limit_chat_messages(only_system), only_system)


class OllamaTests(unittest.TestCase):
    def test_parse_auto_memory_response(self):
        raw = json.dumps({"memories": [
            {"category": "Проекты", "content": "  Делаю робота  "},
            {"category": "Выдуманная", "content": "Факт"},
            {"category": "Общее", "content": "x" * 300},
        ]})
        result = ollama.parse_auto_memory_response(raw)
        self.assertEqual(result, [
            {"category": "Проекты", "content": "Делаю робота"},
            {"category": "Общее", "content": "Факт"},
        ])

    def test_read_ollama_error_body(self):
        err = urllib.error.HTTPError(
            "http://localhost:11434/api/chat", 404, "Not Found", {},
            __import__("io").BytesIO(b'{"error":"model not found"}'),
        )
        self.assertEqual(ollama.read_error_message(err), "model not found")


class BackupTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "Files").mkdir()
        (self.root / "Files" / "note.txt").write_text("тест", encoding="utf-8")
        con = sqlite3.connect(self.root / "assistant_memory.db")
        con.execute("PRAGMA journal_mode = WAL")
        con.execute("CREATE TABLE long_term_memory (id INTEGER PRIMARY KEY, content TEXT)")
        con.execute("INSERT INTO long_term_memory (content) VALUES ('факт')")
        con.commit()
        con.close()
        self.patches = [
            patch.object(backup, "DATA_DIR", self.root),
            patch.object(backup, "USER_FILES_DIR", self.root / "Files"),
            patch.object(backup, "DB_PATH", self.root / "assistant_memory.db"),
            patch.object(backup, "VOICE_SETTINGS_PATH", self.root / "voice_settings.json"),
            patch.object(backup, "PERSONALITY_SETTINGS_PATH", self.root / "personality_settings.json"),
            patch.object(backup, "THEME_SETTINGS_PATH", self.root / "theme_settings.json"),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in self.patches:
            p.stop()
        self.tmp.cleanup()

    def test_create_validate_and_restore(self):
        archive = backup.create_data_backup(self.root / "backup.zip")
        names = backup.validate_backup_archive(archive)
        self.assertIn("assistant_memory.db", names)
        self.assertIn("Files/note.txt", names)
        with zipfile.ZipFile(archive) as zf:
            db_bytes = zf.read("assistant_memory.db")
        # Архив обязан быть в rollback-режиме, иначе deserialize() в 5.1.1 упадёт.
        self.assertEqual(db_bytes[18:20], b"\x01\x01")
        (self.root / "Files" / "note.txt").write_text("изменено", encoding="utf-8")
        backup.restore_data_backup(archive)
        self.assertEqual((self.root / "Files" / "note.txt").read_text(encoding="utf-8"), "тест")


class ChatExportTests(unittest.TestCase):
    def test_markdown_export_preserves_messages_and_uses_readable_speakers(self):
        exported = chat_export.format_conversation_markdown(
            "Проект Алекс",
            [
                ("user", "Привет, **Алекс**!"),
                ("assistant", "Здравствуйте.\n\nГотов помочь."),
            ],
            exported_at="2026-12-26 14:00",
        )
        self.assertIn("# Проект Алекс", exported)
        self.assertIn("Экспортировано: 2026-12-26 14:00", exported)
        self.assertIn("### Пользователь", exported)
        self.assertIn("Привет, **Алекс**!", exported)
        self.assertIn("### Алекс", exported)
        self.assertIn("Готов помочь.", exported)

    def test_markdown_export_handles_unknown_roles_and_empty_content(self):
        exported = chat_export.format_conversation_markdown(
            "Тест", [("tool", "Результат"), ("assistant", "")],
            exported_at="сейчас",
        )
        self.assertIn("### tool", exported)
        self.assertIn("Результат", exported)
        self.assertNotIn("### Алекс\n\n\n", exported)


class UpdaterTests(unittest.TestCase):
    def test_check_release(self):
        payload = json.dumps({
            "tag_name": "5.2.0",
            "name": "Release 5.2.0",
            "html_url": "https://github.com/example/release",
            "draft": False,
            "prerelease": False,
            "assets": [
                {"name": "MyAIAssistant_Setup_5.2.0.exe", "browser_download_url": "https://example.com/setup.exe", "size": 123},
                {"name": "MyAIAssistant_Setup_5.2.0.exe.sha256", "browser_download_url": "https://example.com/setup.exe.sha256", "size": 64},
            ],
        }).encode("utf-8")

        class FakeResponse:
            def read(self):
                return payload
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return False

        with patch("myai.core.updater.urllib.request.urlopen", return_value=FakeResponse()):
            release = check_latest_release()
        self.assertEqual(release["tag"], "5.2.0")
        self.assertEqual(release["installer_name"], "MyAIAssistant_Setup_5.2.0.exe")

    def test_download_checks_sha256(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            installer = root / "source.exe"
            installer.write_bytes(b"installer-content")
            digest = hashlib.sha256(b"installer-content").hexdigest()
            checksum = root / "source.sha256"
            checksum.write_text(digest, encoding="utf-8")
            release = {
                "installer_name": "setup.exe",
                "checksum_name": "setup.exe.sha256",
                "installer_url": installer.as_uri(),
                "checksum_url": checksum.as_uri(),
            }
            progress = []
            result = download_release(release, progress.append, update_dir=root / "updates")
            self.assertEqual(result.name, "setup.exe")
            self.assertEqual(progress[-1], 100)

            checksum.write_text("0" * 64, encoding="utf-8")
            with self.assertRaises(ValueError):
                download_release(release, None, update_dir=root / "updates")


class StyleTests(unittest.TestCase):
    def test_themes_have_distinct_markdown_colors(self):
        dark = markdown_stylesheet("dark")
        light = markdown_stylesheet("light")
        self.assertNotEqual(dark, light)
        self.assertIn(palette("light")["text"], light)
        self.assertIn(palette("dark")["code_bg"], dark)


class UpdaterAssetNameTests(unittest.TestCase):
    def test_installer_name_allows_stable_and_alpha(self):
        import re
        from myai.core.updater import _INSTALLER_NAME_RE
        self.assertTrue(re.fullmatch(_INSTALLER_NAME_RE, "MyAIAssistant_Setup_5.1.1.exe"))
        self.assertTrue(re.fullmatch(_INSTALLER_NAME_RE, "MyAIAssistant_Setup_6.0.0-alpha1.exe"))
        self.assertFalse(re.fullmatch(_INSTALLER_NAME_RE, "MyAIAssistant_Setup_6.0.0-alpha1_Tauri.exe"))


if __name__ == "__main__":
    unittest.main()
