"""Регрессионные тесты атомарного восстановления пользовательских данных."""

import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

from myai.core import backup


class AtomicBackupRestoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.files_dir = self.root / "Files"
        self.files_dir.mkdir()
        (self.files_dir / "note.txt").write_text("старое содержимое", encoding="utf-8")
        (self.root / "voice_settings.json").write_text('{"voice":"old"}', encoding="utf-8")
        self.archive = self.root / "restore.zip"
        with zipfile.ZipFile(self.archive, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("Files/note.txt", "новое содержимое")
            zf.writestr("voice_settings.json", '{"voice":"new"}')
        self.patches = [
            patch.object(backup, "DATA_DIR", self.root),
            patch.object(backup, "USER_FILES_DIR", self.files_dir),
        ]
        for item in self.patches:
            item.start()

    def tearDown(self):
        for item in reversed(self.patches):
            item.stop()
        self.tmp.cleanup()

    def test_failed_restore_rolls_back_already_replaced_files(self):
        original_replace = backup.os.replace
        calls = {"count": 0}

        def fail_second_replace(source, target):
            calls["count"] += 1
            if calls["count"] == 2:
                raise OSError("имитация ошибки применения второго файла")
            return original_replace(source, target)

        with patch.object(backup.os, "replace", side_effect=fail_second_replace):
            with self.assertRaisesRegex(OSError, "имитация ошибки"):
                backup.restore_data_backup(self.archive)

        self.assertEqual((self.files_dir / "note.txt").read_text(encoding="utf-8"), "старое содержимое")
        self.assertEqual((self.root / "voice_settings.json").read_text(encoding="utf-8"), '{"voice":"old"}')
        self.assertEqual(list(self.root.rglob("*.rollback-*")), [])

    def test_preserves_rollback_copy_when_rollback_itself_fails(self):
        original_replace = backup.os.replace
        calls = {"count": 0}

        def fail_apply_and_rollback(source, target):
            calls["count"] += 1
            if calls["count"] in (2, 3):
                raise OSError("имитация отказа замены/отката")
            return original_replace(source, target)

        with patch.object(backup.os, "replace", side_effect=fail_apply_and_rollback):
            with self.assertRaisesRegex(RuntimeError, "rollback-копии не удалены"):
                backup.restore_data_backup(self.archive)

        rollback_files = list(self.root.rglob("*.rollback-*"))
        self.assertEqual(len(rollback_files), 1)
        self.assertEqual(rollback_files[0].read_text(encoding="utf-8"), "старое содержимое")

    def test_rejects_archive_path_traversal(self):
        unsafe = self.root / "unsafe.zip"
        with zipfile.ZipFile(unsafe, "w") as zf:
            zf.writestr("Files/../outside.txt", "must not escape")
        with self.assertRaisesRegex(ValueError, "недопустимые пути"):
            backup.validate_backup_archive(unsafe)


if __name__ == "__main__":
    unittest.main()
