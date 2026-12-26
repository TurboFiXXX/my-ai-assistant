"""Настройки голоса: список голосов загружается в фоне, без блокировки GUI."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QHBoxLayout, QLabel,
    QComboBox, QSlider, QDialogButtonBox,
)

from ..workers.voice_workers import VoicesFetchWorker
from .styles import dialog_stylesheet


class VoiceSettingsDialog(QDialog):
    def __init__(self, parent, settings, theme="dark"):
        super().__init__(parent)
        self.setWindowTitle("Настройки голоса")
        self.setMinimumWidth(390)
        self.setStyleSheet(dialog_stylesheet(theme))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 20)
        layout.setSpacing(12)

        title = QLabel("Голос и озвучивание")
        title.setObjectName("dialogTitle")
        layout.addWidget(title)
        description = QLabel(
            "Настрой голос Алекса, скорость речи и громкость воспроизведения."
        )
        description.setObjectName("dialogDescription")
        description.setWordWrap(True)
        layout.addWidget(description)

        form = QFormLayout()
        form.setSpacing(12)

        self.voice_combo = QComboBox()
        self.voice_combo.addItem("Автоматически (голос Windows)", "")
        self.selected_voice = settings.get("voice", "")
        self._voices_worker = VoicesFetchWorker(self)
        self._voices_worker.ready.connect(self._populate_voices)
        self._voices_worker.finished.connect(self._on_voices_loaded)
        self._voices_worker.start()
        form.addRow("Голос:", self.voice_combo)
        self.voice_status = QLabel("Загружаю доступные голоса Windows…")
        self.voice_status.setWordWrap(True)
        form.addRow("", self.voice_status)

        self.rate_slider = QSlider(Qt.Horizontal)
        self.rate_slider.setRange(-10, 10)
        self.rate_slider.setValue(int(settings.get("rate", 0)))
        self.rate_label = QLabel()
        self.rate_slider.valueChanged.connect(
            lambda value: self.rate_label.setText(f"{value:+d}" if value else "Обычная")
        )
        self.rate_slider.valueChanged.emit(self.rate_slider.value())
        rate_row = QHBoxLayout()
        rate_row.addWidget(self.rate_slider, 1)
        rate_row.addWidget(self.rate_label)
        form.addRow("Скорость:", rate_row)

        self.volume_slider = QSlider(Qt.Horizontal)
        self.volume_slider.setRange(0, 100)
        self.volume_slider.setValue(int(settings.get("volume", 100)))
        self.volume_label = QLabel(f"{self.volume_slider.value()}%")
        self.volume_slider.valueChanged.connect(lambda value: self.volume_label.setText(f"{value}%"))
        volume_row = QHBoxLayout()
        volume_row.addWidget(self.volume_slider, 1)
        volume_row.addWidget(self.volume_label)
        form.addRow("Громкость:", volume_row)

        layout.addLayout(form)
        note = QLabel("Доступны только голоса, установленные в Windows. Для русского произношения нужен русский голосовой пакет.")
        note.setWordWrap(True)
        note.setObjectName("mutedLabel")
        layout.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        save_button = buttons.button(QDialogButtonBox.Save)
        if save_button:
            save_button.setProperty("primary", True)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _on_voices_loaded(self):
        self.voice_status.setText("Список голосов обновлён.")

    def _populate_voices(self, voices):
        current_data = self.selected_voice
        for voice in voices:
            gender = {"Female": "женский", "Male": "мужской"}.get(voice["gender"], voice["gender"])
            label = f'{voice["name"]} — {voice["culture"]}, {gender}'
            self.voice_combo.addItem(label, voice["name"])
        idx = self.voice_combo.findData(current_data)
        self.voice_combo.setCurrentIndex(idx if idx >= 0 else 0)

    def done(self, result):
        if self._voices_worker and self._voices_worker.isRunning():
            self.voice_status.setText(
                "Подождите: загрузка голосов ещё выполняется. Окно закроется после завершения операции."
            )
            return
        super().done(result)

    def values(self):
        return {
            "voice": self.voice_combo.currentData() or "",
            "rate": self.rate_slider.value(),
            "volume": self.volume_slider.value()
        }
