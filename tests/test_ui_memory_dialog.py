"""Регрессионный тест кнопки «Изменить» и порядка кнопок в менеджере памяти."""

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QDialog, QInputDialog, QPushButton

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from myai.core.database import Database
from myai.ui.memory_dialog import MemoryDialog


class MemoryDialogEditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.db = Database(Path(self.tmp.name) / "memory_test.db")
        self.db.insert_memory_ignore("Общее", "Исходный факт", "manual")
        self.rows = self.db.get_memory_rows()

    def tearDown(self):
        self.tmp.cleanup()

    def test_save_button_is_rightmost(self):
        dialog = MemoryDialog(None, self.rows)
        buttons = [b.text() for b in dialog.findChildren(QPushButton)]
        self.assertEqual(buttons[-1], "Сохранить")
        self.assertEqual(buttons[-2], "Отмена")
        dialog.close()

    def test_edit_persists_after_accept(self):
        dialog = MemoryDialog(None, self.rows)
        dialog.list.setCurrentRow(0)
        with patch.object(QInputDialog, "getMultiLineText", return_value=("Изменённый факт", True)), \
             patch.object(QInputDialog, "getText", return_value=("Техника", True)):
            dialog.edit_item()
        rightmost = [b for b in dialog.findChildren(QPushButton)][-1]
        self.assertEqual(rightmost.text(), "Сохранить")
        rightmost.click()
        self.assertEqual(dialog.result(), QDialog.Accepted)

        self.db.save_memory_rows(dialog.rows)
        rows = self.db.get_memory_rows()
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]["content"], "Изменённый факт")
        self.assertEqual(rows[0]["category"], "Техника")

    def test_cancel_category_does_not_modify_row(self):
        dialog = MemoryDialog(None, self.rows)
        dialog.list.setCurrentRow(0)
        with patch.object(QInputDialog, "getMultiLineText", return_value=("Новый текст", True)), \
             patch.object(QInputDialog, "getText", return_value=("", False)):
            dialog.edit_item()
        self.assertEqual(dialog.rows[0]["content"], "Исходный факт")
        self.assertEqual(dialog.rows[0]["category"], "Общее")
        dialog.close()


if __name__ == "__main__":
    unittest.main()
