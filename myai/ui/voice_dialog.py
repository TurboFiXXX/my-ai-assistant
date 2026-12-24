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
        form = QFormLayout()

        self.voice_combo = QComboBox()
        self.voice_combo.addItem("Автоматически (голос Windows)", "")
        self.selected_voice = settings.get("voice", "")
        self._voices_worker = VoicesFetchWorker(self)
        self._voices_worker.ready.connect(self._populate_voices)
        self._voices_worker.start()
        form.addRow("Голос:", self.voice_combo)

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
        note.setStyleSheet("color: #9aa6b8;")
        layout.addWidget(note)
        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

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
            self._voices_worker.wait(2000)
        super().done(result)

    def values(self):
        return {
            "voice": self.voice_combo.currentData() or "",
            "rate": self.rate_slider.value(),
            "volume": self.volume_slider.value()
        }
