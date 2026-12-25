"""UI regression checks for the new application and model settings dialogs."""

import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QComboBox, QTabWidget
from myai.ui.app_settings_dialog import AppSettingsDialog
from myai.ui.model_settings_dialog import ModelSettingsDialog


class SettingsDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_application_settings_sections_and_theme(self):
        dialog = AppSettingsDialog(theme="light")
        tabs = dialog.findChild(QTabWidget)
        self.assertIsNotNone(tabs)
        self.assertEqual(
            [tabs.tabText(i) for i in range(tabs.count())],
            ["Внешний вид", "Поведение", "Голос и общение", "Память и данные", "О приложении"],
        )
        self.assertEqual(dialog.selected_theme(), "light")
        self.assertIn("assistant_memory.db", dialog.database_path.text())
        dialog.close()

    @patch("myai.workers.ollama_workers.fetch_models", return_value=["qwen3:8b", "llama3.2:3b"])
    def test_model_settings_lists_installed_local_models(self, _fetch):
        dialog = ModelSettingsDialog(theme="dark")
        dialog._model_fetch_worker.wait(2000)
        self.app.processEvents()
        self.assertEqual(
            [dialog.local_model_combo.itemText(i) for i in range(dialog.local_model_combo.count())],
            ["qwen3:8b", "llama3.2:3b"],
        )
        self.assertEqual(dialog.provider_combo.currentData(), "ollama")
        dialog.provider_combo.setCurrentIndex(1)
        self.assertEqual(dialog.pages.currentIndex(), 1)
        dialog.close()


if __name__ == "__main__":
    unittest.main()
