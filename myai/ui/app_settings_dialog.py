"""Отдельный центр настроек приложения My AI Assistant 6.0."""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTabWidget,
    QWidget, QComboBox, QFormLayout, QLineEdit,
)

from ..config import APP_VERSION, DATA_DIR, DB_PATH
from .styles import dialog_stylesheet


class AppSettingsDialog(QDialog):
    """Настройки приложения, отделённые от настроек языковых моделей."""

    def __init__(self, parent=None, theme="dark"):
        super().__init__(parent)
        self._theme = theme
        self.setWindowTitle("Настройки приложения")
        self.setMinimumSize(620, 480)
        self.resize(700, 540)

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 20)
        root.setSpacing(14)

        title = QLabel("Настройки приложения")
        title.setObjectName("dialogTitle")
        root.addWidget(title)
        subtitle = QLabel(
            "Общие параметры интерфейса и приложения. Управление локальными "
            "и облачными моделями доступно в отдельном разделе."
        )
        subtitle.setObjectName("dialogDescription")
        subtitle.setWordWrap(True)
        root.addWidget(subtitle)

        self.tabs = QTabWidget()
        root.addWidget(self.tabs, 1)

        appearance = QWidget()
        appearance.setObjectName("settingsPage")
        appearance_form = QFormLayout(appearance)
        appearance_form.setContentsMargins(16, 18, 16, 16)
        appearance_form.setSpacing(14)
        self.theme_combo = QComboBox()
        self.theme_combo.addItem("Светлая", "light")
        self.theme_combo.addItem("Тёмная", "dark")
        self.theme_combo.setCurrentIndex(0 if theme == "light" else 1)
        appearance_form.addRow("Оформление", self.theme_combo)
        appearance_note = QLabel(
            "Используется визуальная система Premium Frosted Glass. "
            "Изменение темы применяется после нажатия «Сохранить»."
        )
        appearance_note.setWordWrap(True)
        appearance_form.addRow("", appearance_note)
        self.tabs.addTab(appearance, "Внешний вид")

        behavior = QWidget()
        behavior.setObjectName("settingsPage")
        behavior_layout = QVBoxLayout(behavior)
        behavior_layout.setContentsMargins(16, 18, 16, 16)
        behavior_text = QLabel(
            "Приложение сохраняет текущие безопасные сценарии работы: "
            "операции с пользовательскими файлами проходят через существующие "
            "проверки и подтверждения. Новые переключатели поведения будут "
            "добавляться только вместе с реально работающими функциями."
        )
        behavior_text.setWordWrap(True)
        behavior_layout.addWidget(behavior_text)
        self.model_button = QPushButton("Настроить локальные и облачные модели")
        self.model_button.clicked.connect(self._open_model_settings)
        behavior_layout.addWidget(self.model_button)
        self.diagnostics_button = QPushButton("Открыть самодиагностику")
        self.diagnostics_button.clicked.connect(self._open_diagnostics)
        behavior_layout.addWidget(self.diagnostics_button)
        self.capabilities_button = QPushButton("Посмотреть возможности приложения")
        self.capabilities_button.clicked.connect(self._open_capabilities)
        behavior_layout.addWidget(self.capabilities_button)
        behavior_layout.addStretch()
        self.tabs.addTab(behavior, "Поведение")

        communication = QWidget()
        communication.setObjectName("settingsPage")
        communication_layout = QVBoxLayout(communication)
        communication_layout.setContentsMargins(16, 18, 16, 16)
        communication_text = QLabel(
            "Голосовые параметры и характер Алекса сохраняются в отдельных "
            "настройках и не смешиваются с настройками языковых моделей."
        )
        communication_text.setWordWrap(True)
        communication_layout.addWidget(communication_text)
        self.voice_button = QPushButton("Открыть настройки голоса")
        self.voice_button.clicked.connect(self._open_voice_settings)
        communication_layout.addWidget(self.voice_button)
        self.personality_button = QPushButton("Настроить характер Алекса")
        self.personality_button.clicked.connect(self._open_personality_settings)
        communication_layout.addWidget(self.personality_button)
        communication_layout.addStretch()
        self.tabs.addTab(communication, "Голос и общение")

        data = QWidget()
        data.setObjectName("settingsPage")
        data_form = QFormLayout(data)
        data_form.setContentsMargins(16, 18, 16, 16)
        self.data_path = QLineEdit(str(DATA_DIR))
        self.data_path.setReadOnly(True)
        self.database_path = QLineEdit(str(DB_PATH))
        self.database_path.setReadOnly(True)
        data_form.addRow("Папка данных", self.data_path)
        data_form.addRow("Файл долговременной памяти", self.database_path)
        data_note = QLabel(
            "Переключение языковой модели не изменяет и не пересоздаёт "
            "assistant_memory.db."
        )
        data_note.setWordWrap(True)
        data_form.addRow("", data_note)
        self.memory_button = QPushButton("Открыть менеджер долговременной памяти")
        self.memory_button.clicked.connect(self._open_memory_manager)
        data_form.addRow("", self.memory_button)
        self.tabs.addTab(data, "Память и данные")

        about = QWidget()
        about.setObjectName("settingsPage")
        about_form = QFormLayout(about)
        about_form.setContentsMargins(16, 18, 16, 16)
        about_form.addRow("Приложение", QLabel("My AI Assistant"))
        about_form.addRow("Версия", QLabel(APP_VERSION))
        about_form.addRow("Дизайн", QLabel("Premium Frosted Glass"))
        self.tabs.addTab(about, "О приложении")

        footer = QHBoxLayout()
        footer.addStretch()
        self.cancel_button = QPushButton("Отмена")
        self.cancel_button.clicked.connect(self.reject)
        footer.addWidget(self.cancel_button)
        self.save_button = QPushButton("Сохранить")
        self.save_button.setProperty("primary", True)
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(self.accept)
        footer.addWidget(self.save_button)
        root.addLayout(footer)

        self.setStyleSheet(dialog_stylesheet(theme))

    def selected_theme(self):
        return self.theme_combo.currentData()

    def _call_parent(self, method_name):
        parent = self.parent()
        callback = getattr(parent, method_name, None) if parent is not None else None
        if callable(callback):
            callback()

    def _open_model_settings(self):
        self._call_parent("open_model_settings")

    def _open_diagnostics(self):
        self._call_parent("open_diagnostics")

    def _open_capabilities(self):
        self._call_parent("open_capabilities")

    def _open_memory_manager(self):
        self._call_parent("open_memory_manager")

    def _open_voice_settings(self):
        if self.parent() is not None:
            self.parent().open_voice_settings()

    def _open_personality_settings(self):
        if self.parent() is not None:
            self.parent().open_personality_settings()
