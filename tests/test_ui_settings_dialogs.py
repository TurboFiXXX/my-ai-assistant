"""UI regression checks for the new application and model settings dialogs."""

import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QDialog, QLabel, QComboBox, QTabWidget
from myai.ui.app_settings_dialog import AppSettingsDialog
from myai.ui.model_settings_dialog import ModelSettingsDialog
from myai.ui.personality_dialog import PersonalitySettingsDialog
from myai.ui.memory_dialog import MemoryDialog
from myai.ui.diagnostics_dialog import DiagnosticsDialog
from myai.ui.voice_dialog import VoiceSettingsDialog
from myai.ui.history_dialog import HistorySearchDialog
from myai.config import DEFAULT_PERSONALITY
from myai.ui.main_window import header_visibility_for_width


class SettingsDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        # UI tests must not depend on a locally running Ollama server.
        self._fetch_models_patch = patch(
            "myai.workers.ollama_workers.fetch_models",
            return_value=["qwen3:8b", "llama3.2:3b"],
        )
        self._fetch_models_patch.start()

    def tearDown(self):
        self._fetch_models_patch.stop()

    def test_secondary_dialogs_use_shared_description_style(self):
        personality = PersonalitySettingsDialog(dict(DEFAULT_PERSONALITY), theme="light")
        memory = MemoryDialog(None, [], theme="dark")
        diagnostics = DiagnosticsDialog(theme="light")
        history = HistorySearchDialog(None, theme="dark")
        try:
            for dialog, expected_title in (
                (personality, "Характер ассистента"),
                (memory, "Долговременная память"),
                (diagnostics, "Самодиагностика"),
                (history, "Поиск по истории"),
            ):
                title = dialog.findChild(QLabel, "dialogTitle")
                self.assertIsNotNone(title)
                self.assertEqual(title.text(), expected_title)
                self.assertIsNotNone(dialog.findChild(QLabel, "dialogDescription"))
        finally:
            personality.close()
            memory.close()
            diagnostics.close()
            history.close()

    def test_memory_dialog_exposes_backup_actions(self):
        dialog = MemoryDialog(None, [], theme="dark")
        try:
            self.assertEqual(dialog.import_btn.text(), "Импортировать")
            self.assertEqual(dialog.export_btn.text(), "Экспортировать")
            self.assertTrue(dialog.import_btn.isEnabled())
            self.assertTrue(dialog.export_btn.isEnabled())
        finally:
            dialog.close()

    def test_voice_dialog_uses_shared_title_and_description_styles(self):
        with patch("myai.ui.voice_dialog.VoicesFetchWorker") as worker_class:
            worker = worker_class.return_value
            worker.isRunning.return_value = False
            dialog = VoiceSettingsDialog(
                None, {"voice": "", "rate": 0, "volume": 100}, theme="dark"
            )
            try:
                self.assertEqual(
                    dialog.findChild(QLabel, "dialogTitle").text(),
                    "Голос и озвучивание",
                )
                self.assertIsNotNone(
                    dialog.findChild(QLabel, "dialogDescription")
                )
            finally:
                dialog.close()

    def test_header_visibility_adapts_to_available_width(self):
        wide = header_visibility_for_width(1500)
        compact = header_visibility_for_width(1180)
        narrow = header_visibility_for_width(900)
        self.assertTrue(wide["show_secondary_actions"])
        self.assertFalse(compact["show_secondary_actions"])
        self.assertTrue(compact["show_model_selector"])
        self.assertFalse(narrow["show_model_selector"])
        self.assertFalse(narrow["show_model_refresh"])
        self.assertTrue(narrow["show_more_menu"])
        self.assertTrue(narrow["compact_theme_label"])

    def test_application_settings_sections_and_theme(self):
        dialog = AppSettingsDialog(theme="light")
        tabs = dialog.findChild(QTabWidget)
        self.assertIsNotNone(tabs)
        self.assertEqual(
            [tabs.tabText(i) for i in range(tabs.count())],
            ["Внешний вид", "Поведение", "Голос и общение", "Память и данные", "О приложении"],
        )
        self.assertEqual(dialog.selected_theme(), "light")
        self.assertEqual(dialog.findChild(QLabel, "dialogTitle").text(), "Настройки приложения")
        self.assertEqual(dialog.findChild(QLabel, "dialogDescription").objectName(), "dialogDescription")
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
        self.assertIsNotNone(dialog.temperature_spin)
        self.assertIsNotNone(dialog.context_spin)
        self.assertEqual(dialog.findChild(__import__("PySide6.QtWidgets", fromlist=["QLabel"]).QLabel, "dialogTitle").text(), "Модели")
        self.assertEqual(dialog.findChild(__import__("PySide6.QtWidgets", fromlist=["QLabel"]).QLabel, "dialogDescription").objectName(), "dialogDescription")
        dialog.provider_combo.setCurrentIndex(1)
        self.assertEqual(dialog.pages.currentIndex(), 1)
        dialog.temperature_spin.setValue(1.1)
        dialog.top_p_spin.setValue(0.85)
        dialog.context_spin.setValue(8192)
        dialog.max_tokens_spin.setValue(3000)
        self.assertEqual(dialog.temperature_spin.value(), 1.1)
        dialog.close()

    @patch("myai.ui.model_settings_dialog.save_generation_settings")
    @patch("myai.ui.model_settings_dialog.save_model_settings")
    def test_model_dialog_saves_generation_preferences(self, save_model, save_generation):
        dialog = ModelSettingsDialog(theme="dark")
        if dialog._model_fetch_worker is not None:
            self.assertTrue(dialog._model_fetch_worker.wait(7000))
            self.app.processEvents()
        dialog.local_model_combo.setCurrentText("qwen3:8b")
        dialog.temperature_spin.setValue(0.4)
        dialog.top_p_spin.setValue(0.8)
        dialog.context_spin.setValue(8192)
        dialog.max_tokens_spin.setValue(1500)
        dialog.save()
        save_generation.assert_called_once_with({
            "temperature": 0.4, "top_p": 0.8,
            "num_ctx": 8192, "max_tokens": 1500,
        })
        self.assertEqual(dialog.result(), QDialog.DialogCode.Accepted)
        dialog.close()

    def test_custom_api_endpoint_survives_provider_switches(self):
        dialog = ModelSettingsDialog(theme="dark")
        if dialog._model_fetch_worker is not None:
            self.assertTrue(dialog._model_fetch_worker.wait(7000))
            self.app.processEvents()

        dialog.service_combo.setCurrentIndex(1)
        custom_url = "https://api.example.test/v1"
        dialog.base_url.setText(custom_url)
        dialog.service_combo.setCurrentIndex(0)
        self.assertEqual(dialog.base_url.text(), "https://api.openai.com/v1")
        dialog.service_combo.setCurrentIndex(1)
        self.assertEqual(dialog.base_url.text(), custom_url)
        dialog.close()

    @patch("myai.ui.model_settings_dialog.QMessageBox.critical")
    @patch("myai.ui.model_settings_dialog.save_model_settings", side_effect=OSError("disk is full"))
    def test_model_dialog_reports_local_settings_write_failure(
        self, _save_settings, critical
    ):
        dialog = ModelSettingsDialog(theme="dark")
        if dialog._model_fetch_worker is not None:
            self.assertTrue(dialog._model_fetch_worker.wait(7000))
            self.app.processEvents()
        dialog.provider_combo.setCurrentIndex(0)
        dialog.local_model_combo.setCurrentText("qwen3:8b")
        dialog.save()
        critical.assert_called_once()
        self.assertIn("disk is full", critical.call_args.args[2])
        self.assertNotEqual(dialog.result(), QDialog.DialogCode.Accepted)
        dialog.close()

    def test_model_dialog_cannot_close_while_worker_is_running(self):
        class RunningWorker:
            running = True

            def isRunning(self):
                return self.running

        dialog = ModelSettingsDialog(theme="dark")
        # Replace the just-started local fetch worker with a deterministic
        # running-state double; this test does not depend on network timing.
        if dialog._model_fetch_worker is not None:
            self.assertTrue(dialog._model_fetch_worker.wait(7000))
            self.app.processEvents()
            self.assertFalse(dialog._model_fetch_worker.isRunning())
        worker = RunningWorker()
        dialog._cloud_verify_worker = worker
        dialog.show()
        dialog._update_action_buttons()
        self.assertFalse(dialog.save_button.isEnabled())
        self.assertFalse(dialog.cancel_button.isEnabled())

        dialog.done(0)
        self.assertTrue(dialog.isVisible())
        self.assertIn("Подожди", dialog.operation_status.text())

        worker.running = False
        dialog._update_action_buttons()
        self.assertTrue(dialog.save_button.isEnabled())
        dialog.done(0)
        self.assertFalse(dialog.isVisible())


if __name__ == "__main__":
    unittest.main()
