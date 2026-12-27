"""Единый раздел выбора локальной и облачной языковой модели."""

from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QComboBox,
    QLineEdit, QFormLayout, QStackedWidget, QWidget, QMessageBox,
    QGroupBox, QDoubleSpinBox, QSpinBox,
)
from PySide6.QtCore import Qt

from ..config import (
    DEFAULT_MODEL, load_model_settings, save_model_settings,
    load_cloud_settings, save_provider_settings,
    load_generation_settings, save_generation_settings,
)
from ..workers.ollama_workers import ModelFetchWorker, CloudVerifyWorker, CloudModelsFetchWorker
from ..core.model_providers import verify_cloud_connection, normalize_api_base_url
from ..core.secrets_store import load_api_key, save_api_key
from .styles import dialog_stylesheet


class ModelSettingsDialog(QDialog):
    def __init__(self, parent=None, theme="dark"):
        super().__init__(parent)
        self.setWindowTitle("Настройки моделей")
        self.setMinimumSize(660, 650)
        self.resize(720, 700)
        self._model_settings = load_model_settings()
        self._cloud_settings = load_cloud_settings()
        self._generation_settings = load_generation_settings()
        self._model_fetch_worker = None
        self._cloud_verify_worker = None
        self._cloud_models_worker = None

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 20)
        root.setSpacing(12)
        title = QLabel("Модели")
        title.setObjectName("dialogTitle")
        root.addWidget(title)
        description = QLabel(
            "Выбери установленную локальную модель Ollama или подключи облачный "
            "сервис через OpenAI-compatible API."
        )
        description.setObjectName("dialogDescription")
        description.setWordWrap(True)
        root.addWidget(description)

        self.provider_combo = QComboBox()
        self.provider_combo.addItem("Локальная модель · Ollama", "ollama")
        self.provider_combo.addItem("Облачная модель · OpenAI-compatible API", "openai_compatible")
        self.provider_combo.setCurrentIndex(
            0 if self._model_settings.get("provider", "ollama") == "ollama" else 1
        )
        root.addWidget(self.provider_combo)

        self.pages = QStackedWidget()
        root.addWidget(self.pages, 1)

        local_page = QWidget()
        local_page.setObjectName("settingsPage")
        local_form = QFormLayout(local_page)
        local_form.setContentsMargins(12, 16, 12, 16)
        self.local_model_combo = QComboBox()
        self.local_model_combo.setEditable(False)
        self.local_status = QLabel("Получаю список моделей Ollama…")
        self.local_status.setWordWrap(True)
        local_form.addRow("Установленные модели", self.local_model_combo)
        local_form.addRow("", self.local_status)
        self.local_refresh_button = QPushButton("Обновить список")
        self.local_refresh_button.clicked.connect(self.refresh_local_models)
        local_form.addRow("", self.local_refresh_button)
        self.pages.addWidget(local_page)

        cloud_page = QWidget()
        cloud_page.setObjectName("settingsPage")
        cloud_form = QFormLayout(cloud_page)
        cloud_form.setContentsMargins(12, 16, 12, 16)
        self.service_combo = QComboBox()
        self.service_combo.addItem("OpenAI", "openai")
        self.service_combo.addItem("Другой OpenAI-compatible API", "custom")
        self.service_combo.setCurrentIndex(0 if self._cloud_settings.get("service", "openai") == "openai" else 1)
        self._last_service = self.service_combo.currentData()
        self._custom_base_url = (
            self._cloud_settings.get("base_url", "")
            if self._last_service == "custom" else ""
        )
        self.service_combo.currentIndexChanged.connect(self._service_changed)
        self.base_url = QLineEdit(self._cloud_settings.get("base_url", "https://api.openai.com/v1"))
        self.base_url.setPlaceholderText("https://api.openai.com/v1")
        self.cloud_model = QComboBox()
        self.cloud_model.setEditable(True)
        self.cloud_model.addItem(self._cloud_settings.get("model", "gpt-4.1-mini"))
        self.cloud_model.setCurrentText(self._cloud_settings.get("model", "gpt-4.1-mini"))
        self.cloud_model.setToolTip("Можно выбрать модель из списка API или ввести её идентификатор вручную.")
        self.api_key = QLineEdit()
        self.api_key.setEchoMode(QLineEdit.Password)
        self.api_key.setPlaceholderText("Вставь API-ключ; сохранённый ключ не отображается")
        self.key_status = QLabel()
        try:
            self.key_status.setText("Ключ сохранён в защищённом хранилище Windows." if load_api_key() else "API-ключ ещё не добавлен.")
        except Exception as exc:
            self.key_status.setText("Защищённое хранилище недоступно: " + str(exc))
        self.key_status.setWordWrap(True)
        cloud_form.addRow("Провайдер", self.service_combo)
        cloud_form.addRow("API endpoint", self.base_url)
        cloud_form.addRow("Название модели", self.cloud_model)
        self.cloud_models_button = QPushButton("Загрузить доступные модели")
        self.cloud_models_button.clicked.connect(self.refresh_cloud_models)
        cloud_form.addRow("", self.cloud_models_button)
        cloud_form.addRow("API-ключ", self.api_key)
        cloud_form.addRow("", self.key_status)
        self.verify_button = QPushButton("Проверить соединение")
        self.verify_button.clicked.connect(self.verify_connection)
        cloud_form.addRow("", self.verify_button)
        self.pages.addWidget(cloud_page)

        self.provider_combo.currentIndexChanged.connect(self.pages.setCurrentIndex)
        self.pages.setCurrentIndex(self.provider_combo.currentIndex())

        generation_group = QGroupBox("Параметры генерации")
        generation_form = QFormLayout(generation_group)
        generation_form.setContentsMargins(12, 12, 12, 10)
        generation_form.setSpacing(8)
        self.temperature_spin = QDoubleSpinBox()
        self.temperature_spin.setRange(0.0, 2.0)
        self.temperature_spin.setSingleStep(0.1)
        self.temperature_spin.setDecimals(1)
        self.temperature_spin.setValue(self._generation_settings["temperature"])
        self.temperature_spin.setToolTip("Ниже — более предсказуемые ответы; выше — больше вариативности.")
        self.top_p_spin = QDoubleSpinBox()
        self.top_p_spin.setRange(0.01, 1.0)
        self.top_p_spin.setSingleStep(0.05)
        self.top_p_spin.setDecimals(2)
        self.top_p_spin.setValue(self._generation_settings["top_p"])
        self.context_spin = QSpinBox()
        self.context_spin.setRange(512, 32768)
        self.context_spin.setSingleStep(512)
        self.context_spin.setSuffix(" токенов")
        self.context_spin.setValue(self._generation_settings["num_ctx"])
        self.max_tokens_spin = QSpinBox()
        self.max_tokens_spin.setRange(1, 32768)
        self.max_tokens_spin.setSingleStep(256)
        self.max_tokens_spin.setSuffix(" токенов")
        self.max_tokens_spin.setValue(self._generation_settings["max_tokens"])
        generation_form.addRow("Температура", self.temperature_spin)
        generation_form.addRow("Top-p", self.top_p_spin)
        generation_form.addRow("Контекст Ollama", self.context_spin)
        generation_form.addRow("Максимум ответа", self.max_tokens_spin)
        generation_note = QLabel(
            "Температура и Top-p применяются к обеим платформам. "
            "Контекст задаётся только для Ollama; история локального чата автоматически "
            "подстраивается под него с резервом на ответ (оценка по символам, не точный токенизатор). "
            "Для облачной модели размер контекста определяется API-провайдером."
        )
        generation_note.setObjectName("dialogDescription")
        generation_note.setWordWrap(True)
        generation_form.addRow("", generation_note)
        root.addWidget(generation_group)

        footer = QHBoxLayout()
        footer.addStretch()
        self.operation_status = QLabel("")
        self.operation_status.setWordWrap(True)
        root.addWidget(self.operation_status)

        self.cancel_button = QPushButton("Отмена")
        self.cancel_button.clicked.connect(self.reject)
        footer.addWidget(self.cancel_button)
        self.save_button = QPushButton("Сохранить")
        self.save_button.setProperty("primary", True)
        self.save_button.setDefault(True)
        self.save_button.clicked.connect(self.save)
        footer.addWidget(self.save_button)
        root.addLayout(footer)

        self.setStyleSheet(dialog_stylesheet(theme))
        self.refresh_local_models()

    def _service_changed(self):
        service = self.service_combo.currentData()
        if self._last_service == "custom":
            self._custom_base_url = self.base_url.text().strip()
        if service == "openai":
            self.base_url.setText("https://api.openai.com/v1")
        else:
            self.base_url.setText(self._custom_base_url)
        self._last_service = service

    def refresh_local_models(self):
        if self._model_fetch_worker is not None and self._model_fetch_worker.isRunning():
            return
        self.local_refresh_button.setEnabled(False)
        self.local_status.setText("Получаю список моделей Ollama в фоновом режиме…")
        self._model_fetch_worker = ModelFetchWorker(self)
        self._model_fetch_worker.ready.connect(self._on_local_models_loaded)
        self._model_fetch_worker.finished.connect(self._update_action_buttons)
        self._model_fetch_worker.finished.connect(
            lambda: self.local_refresh_button.setEnabled(True)
        )
        self._update_action_buttons()
        self._model_fetch_worker.start()

    def _on_local_models_loaded(self, names, error):
        self.local_model_combo.clear()
        if names:
            self.local_model_combo.addItems(names)
            saved = self._model_settings.get("local_model", DEFAULT_MODEL)
            if saved in names:
                self.local_model_combo.setCurrentText(saved)
            elif DEFAULT_MODEL in names:
                self.local_model_combo.setCurrentText(DEFAULT_MODEL)
            self.local_status.setText(f"Найдено локальных моделей: {len(names)}")
        elif error:
            self.local_status.setText("Не удалось получить список Ollama: " + error)
        else:
            self.local_status.setText(
                "Ollama доступна, но установленные модели не найдены."
            )

    def refresh_cloud_models(self):
        if self._cloud_models_worker is not None and self._cloud_models_worker.isRunning():
            return
        key = self.api_key.text().strip()
        if not key:
            try:
                key = load_api_key()
            except Exception as exc:
                self.operation_status.setText("Не удалось прочитать защищённый API-ключ: " + str(exc))
                return
        if not key:
            self.operation_status.setText("Добавь API-ключ, чтобы загрузить список моделей.")
            return
        settings = {"base_url": self.base_url.text().strip()}
        self.cloud_models_button.setEnabled(False)
        self.cloud_models_button.setText("Загружаю модели…")
        self.operation_status.setText("Запрашиваю список моделей у API-провайдера…")
        self._cloud_models_worker = CloudModelsFetchWorker(settings, key, self)
        self._cloud_models_worker.completed_models.connect(self._on_cloud_models_loaded)
        self._cloud_models_worker.finished.connect(lambda: self.cloud_models_button.setEnabled(True))
        self._cloud_models_worker.finished.connect(lambda: self.cloud_models_button.setText("Загрузить доступные модели"))
        self._cloud_models_worker.finished.connect(self._update_action_buttons)
        self._update_action_buttons()
        self._cloud_models_worker.start()

    def _on_cloud_models_loaded(self, names, error):
        if error:
            self.operation_status.setText("Не удалось загрузить список моделей: " + error)
            return
        selected = self.cloud_model.currentText().strip()
        self.cloud_model.clear()
        self.cloud_model.addItems(names)
        self.cloud_model.setCurrentText(selected if selected else names[0])
        self.operation_status.setText(f"Загружено моделей: {len(names)}. Можно выбрать модель или ввести ID вручную.")

    def verify_connection(self):
        if self._cloud_verify_worker is not None and self._cloud_verify_worker.isRunning():
            return
        key = self.api_key.text().strip()
        if not key:
            try:
                key = load_api_key()
            except Exception as exc:
                QMessageBox.warning(self, "Проверка API", str(exc))
                return
        if not key:
            QMessageBox.warning(self, "Проверка API", "Сначала добавь API-ключ.")
            return
        settings = {
            "provider": "openai_compatible",
            "service": self.service_combo.currentData(),
            "base_url": self.base_url.text().strip(),
            "model": self.cloud_model.currentText().strip(),
        }
        self.verify_button.setEnabled(False)
        self.verify_button.setText("Проверяю соединение…")
        self._cloud_verify_worker = CloudVerifyWorker(settings, key, self)
        self._cloud_verify_worker.completed_check.connect(self._on_cloud_verify_completed)
        self._cloud_verify_worker.finished.connect(
            lambda: self.verify_button.setEnabled(True)
        )
        self._cloud_verify_worker.finished.connect(
            lambda: self.verify_button.setText("Проверить соединение")
        )
        self._cloud_verify_worker.finished.connect(self._update_action_buttons)
        self._update_action_buttons()
        self._cloud_verify_worker.start()

    def _workers_running(self):
        return any(
            worker is not None and worker.isRunning()
            for worker in (self._model_fetch_worker, self._cloud_verify_worker, self._cloud_models_worker)
        )

    def _update_action_buttons(self):
        running = self._workers_running()
        self.save_button.setEnabled(not running)
        self.cancel_button.setEnabled(not running)
        if running:
            self.operation_status.setText(
                "Выполняется фоновая операция. Закрыть настройки можно после её завершения."
            )
        else:
            self.operation_status.clear()

    def done(self, result):
        # QThread is owned by this dialog. Never destroy the dialog while a
        # worker is running: Qt would otherwise abort the process.
        if self._workers_running():
            self.operation_status.setText(
                "Подожди завершения фоновой операции, затем закрой это окно."
            )
            return
        super().done(result)

    def _on_cloud_verify_completed(self, success, error):
        if success:
            QMessageBox.information(
                self, "Проверка API", "Соединение успешно. API вернул ответ."
            )
        else:
            QMessageBox.warning(
                self, "Проверка API", f"Не удалось подключиться:\n{error}"
            )

    def save(self):
        if self._workers_running():
            self.operation_status.setText(
                "Сохранение временно недоступно: дождись завершения фоновой операции."
            )
            return
        provider = self.provider_combo.currentData()
        if provider == "ollama":
            local_model = self.local_model_combo.currentText().strip()
            if not local_model:
                QMessageBox.warning(self, "Настройки моделей", "Сначала установи модель в Ollama.")
                return
            try:
                save_model_settings({"provider": "ollama", "local_model": local_model})
            except Exception as exc:
                QMessageBox.critical(
                    self, "Не удалось сохранить настройки",
                    f"Настройки локальной модели не сохранены.\n\n{exc}",
                )
                return
        else:
            base_url = self.base_url.text().strip()
            model = self.cloud_model.currentText().strip()
            if not base_url or not model:
                QMessageBox.warning(self, "Настройки моделей", "Укажи API endpoint и название модели.")
                return
            try:
                base_url = normalize_api_base_url(base_url)
            except ValueError as exc:
                QMessageBox.warning(self, "Настройки моделей", str(exc))
                return
            try:
                if self.api_key.text().strip():
                    save_api_key(self.api_key.text())
                elif not load_api_key():
                    QMessageBox.warning(self, "Настройки моделей", "Добавь API-ключ перед выбором облачной модели.")
                    return
            except Exception as exc:
                QMessageBox.critical(self, "Защищённое хранилище", str(exc))
                return
            try:
                save_provider_settings(
                    {
                        "provider": "openai_compatible",
                        "service": self.service_combo.currentData(),
                        "base_url": base_url,
                        "model": model,
                    },
                    {
                        "provider": "openai_compatible",
                        "local_model": self._model_settings.get("local_model", DEFAULT_MODEL),
                    },
                )
            except Exception as exc:
                QMessageBox.critical(
                    self, "Не удалось сохранить настройки",
                    "Настройки облачной модели не сохранены. "
                    "Приложение попыталось восстановить прежние параметры подключения.\n\n"
                    f"{exc}",
                )
                return
        try:
            save_generation_settings({
                "temperature": self.temperature_spin.value(),
                "top_p": self.top_p_spin.value(),
                "num_ctx": self.context_spin.value(),
                "max_tokens": self.max_tokens_spin.value(),
            })
        except Exception as exc:
            QMessageBox.critical(
                self, "Параметры генерации",
                f"Не удалось сохранить параметры генерации. Проверь доступность папки данных.\n\n{exc}",
            )
            return
        self.accept()
