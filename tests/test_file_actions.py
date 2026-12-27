"""Тесты безопасных действий с файлами из чата (подтверждение, .bak, изоляция путей)."""

import tempfile
import unittest
from pathlib import Path

from myai.core import file_actions


class FileActionsTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.prev_dir = file_actions.USER_FILES_DIR
        self.prev_audit = file_actions.AUDIT_PATH
        file_actions.USER_FILES_DIR = self.root
        file_actions.AUDIT_PATH = self.root / "audit.jsonl"
        file_actions._pending.clear()

    def tearDown(self):
        file_actions.USER_FILES_DIR = self.prev_dir
        file_actions.AUDIT_PATH = self.prev_audit
        file_actions._pending.clear()
        self.tmp.cleanup()

    def test_parse_command(self):
        self.assertIsNone(file_actions.parse_command("расскажи про Python"))
        self.assertEqual(file_actions.parse_command("создай файл: note.txt")["action"], "create")
        (self.root / "note.txt").write_text("строка", encoding="utf-8")
        self.assertEqual(file_actions.parse_command("измени файл: note.txt | замени строку")["action"], "edit")

    def test_create_requires_confirmation_and_rejects_overwrite(self):
        proposal = file_actions.prepare_create("note.txt", "Привет")
        with self.assertRaises(ValueError):
            file_actions.confirm(proposal["approve_token"], False)
        self.assertFalse((self.root / "note.txt").exists())
        res = file_actions.confirm(proposal["approve_token"], True)
        self.assertTrue(res["ok"])
        self.assertEqual((self.root / "note.txt").read_text(encoding="utf-8"), "Привет")
        with self.assertRaises(FileExistsError):
            file_actions.prepare_create("note.txt", "Другой текст")
        with self.assertRaises(ValueError):
            file_actions.confirm(proposal["approve_token"], True)
        self.assertIn("file_action_executed", file_actions.AUDIT_PATH.read_text(encoding="utf-8"))

    def test_edit_creates_bak_once(self):
        file_actions.confirm(file_actions.prepare_create("note.txt", "Оригинал")["approve_token"], True)
        proposal = file_actions.prepare_edit("note.txt", "Новое содержимое")
        res = file_actions.confirm(proposal["approve_token"], True)
        self.assertEqual(res["backup"], "note.txt.bak")
        self.assertEqual((self.root / "note.txt.bak").read_text(encoding="utf-8"), "Оригинал")
        self.assertEqual((self.root / "note.txt").read_text(encoding="utf-8"), "Новое содержимое")
        with self.assertRaises(FileExistsError):
            file_actions.confirm(file_actions.prepare_edit("note.txt", "Ещё раз")["approve_token"], True)

    def test_path_isolation(self):
        with self.assertRaises(ValueError):
            file_actions.prepare_create("../escape.txt", "плохо")
        with self.assertRaises(ValueError):
            file_actions.prepare_create("secret.exe", "плохо")


if __name__ == "__main__":
    unittest.main()
