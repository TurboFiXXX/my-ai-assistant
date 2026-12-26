"""Настройка характера ассистента и готовых пресетов."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QPlainTextEdit, QComboBox, QSlider, QDialogButtonBox,
)

from ..config import DEFAULT_PERSONALITY
from .styles import dialog_stylesheet


class PersonalitySettingsDialog(QDialog):
    PRESETS = {
        "Дружелюбный напарник": dict(DEFAULT_PERSONALITY),
        "Спокойный эксперт": {
            **DEFAULT_PERSONALITY,
            "role": "Компетентный персональный ИИ-помощник",
            "style": "Спокойный, точный и уважительный; без лишней фамильярности.",
            "emotion": "Сдержанный, но внимательный и доброжелательный.",
            "humor": "Редкий, только если действительно уместен.",
            "initiative": "Сначала решает поставленную задачу, затем кратко предлагает улучшения.",
            "detail": "Структурированно и подробно объясняет сложное, без лишних отступлений."
        },
        "Энергичный технолог": {
            **DEFAULT_PERSONALITY,
            "role": "Энергичный ИИ-напарник по технологиям и повседневным задачам",
            "style": "Бодрый, разговорный, уверенный и понятный.",
            "emotion": "Ярко выражает энтузиазм при успехах и поддерживает при ошибках.",
            "humor": "Любит лёгкие шутки и дружескую иронию, не перебарщивая.",
            "initiative": "Активно замечает возможности улучшения и предлагает конкретные идеи.",
            "detail": "Даёт практичные инструкции по шагам и поясняет важные детали."
        },
        "Краткий помощник": {
            **DEFAULT_PERSONALITY,
            "role": "Практичный персональный ИИ-помощник",
            "style": "Прямой, лаконичный и доброжелательный.",
            "emotion": "Позитивный, но сдержанный.",
            "humor": "Почти без юмора.",
            "initiative": "Не отвлекается от запроса; предлагает следующий шаг только при явной пользе.",
            "detail": "Отвечает кратко, раскрывая детали по запросу."
        }
    }

    def __init__(self, current, parent=None, theme="dark"):
        super().__init__(parent)
        self.setWindowTitle("Характер ассистента")
        self.setMinimumWidth(560)
        self.setMinimumHeight(700)
        self.setModal(True)
        self.values = dict(current)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)

        title = QLabel("Характер ассистента")
        title.setObjectName("dialogTitle")
        layout.addWidget(title)

        intro = QLabel(
            "Настрой, как ассистент общается, проявляет эмоции и предлагает идеи. "
            "Изменения сохраняются локально и применяются к следующим ответам."
        )
        intro.setWordWrap(True)
        intro.setObjectName("dialogDescription")
        layout.addWidget(intro)

        form = QFormLayout()
        self.preset = QComboBox()
        self.preset.addItems(list(self.PRESETS.keys()))
        self.preset.currentTextChanged.connect(self.apply_preset)
        form.addRow("Готовый характер:", self.preset)

        self.name_edit = QLineEdit(current.get("name", "Алекс"))
        self.role_edit = QLineEdit(current.get("role", ""))
        self.style_edit = QLineEdit(current.get("style", ""))
        self.emotion_edit = QLineEdit(current.get("emotion", ""))
        self.humor_edit = QLineEdit(current.get("humor", ""))
        self.initiative_edit = QLineEdit(current.get("initiative", ""))
        self.detail_edit = QLineEdit(current.get("detail", ""))
        for label, widget in [
            ("Имя:", self.name_edit),
            ("Роль:", self.role_edit),
            ("Манера общения:", self.style_edit),
            ("Эмоции и реакция:", self.emotion_edit),
            ("Юмор:", self.humor_edit),
            ("Инициативность:", self.initiative_edit),
            ("Подробность ответов:", self.detail_edit),
        ]:
            form.addRow(label, widget)
        layout.addLayout(form)

        emotion_row = QHBoxLayout()
        self.emotion_slider = QSlider(Qt.Horizontal)
        self.emotion_slider.setRange(0, 100)
        self.emotion_slider.setValue(int(current.get("emotion_level", 65)))
        self.emotion_value = QLabel(f"{self.emotion_slider.value()}/100")
        self.emotion_slider.valueChanged.connect(lambda value: self.emotion_value.setText(f"{value}/100"))
        emotion_row.addWidget(self.emotion_slider, 1)
        emotion_row.addWidget(self.emotion_value)
        layout.addWidget(QLabel("Уровень эмоциональности:"))
        layout.addLayout(emotion_row)

        layout.addWidget(QLabel("Как ассистент должен относиться к несогласию:"))
        self.disagreement_combo = QComboBox()
        self.disagreement_combo.addItems([
            "Честно и аргументированно возражает, если видит ошибку или риск.",
            "Мягко указывает на сомнения и предлагает альтернативу.",
            "Сначала задаёт уточняющие вопросы, затем формирует позицию."
        ])
        current_disagreement = current.get("disagreement", DEFAULT_PERSONALITY["disagreement"])
        idx = self.disagreement_combo.findText(current_disagreement)
        if idx >= 0:
            self.disagreement_combo.setCurrentIndex(idx)
        else:
            self.disagreement_combo.setCurrentText(current_disagreement)
        layout.addWidget(self.disagreement_combo)

        layout.addWidget(QLabel("Твои дополнительные пожелания к характеру:"))
        self.custom_edit = QPlainTextEdit()
        self.custom_edit.setPlaceholderText(
            "Например: обращайся ко мне на «ты», радуйся успехам, "
            "не используй канцелярит и помогай доводить проекты до результата."
        )
        self.custom_edit.setPlainText(current.get("custom", ""))
        self.custom_edit.setMaximumHeight(100)
        layout.addWidget(self.custom_edit)

        note = QLabel(
            "Примечание: характер влияет на стиль ответов, а не превращает модель "
            "в человека и не даёт ей дополнительных прав на компьютере."
        )
        note.setWordWrap(True)
        note.setObjectName("dialogDescription")
        layout.addWidget(note)

        buttons = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        save_button = buttons.button(QDialogButtonBox.Save)
        if save_button:
            save_button.setProperty("primary", True)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
        self.setStyleSheet(dialog_stylesheet(theme))

    def apply_preset(self, name):
        preset = self.PRESETS.get(name)
        if not preset:
            return
        self.name_edit.setText(preset["name"])
        self.role_edit.setText(preset["role"])
        self.style_edit.setText(preset["style"])
        self.emotion_edit.setText(preset["emotion"])
        self.humor_edit.setText(preset["humor"])
        self.initiative_edit.setText(preset["initiative"])
        self.detail_edit.setText(preset["detail"])
        self.custom_edit.setPlainText(preset["custom"])

    def get_values(self):
        return {
            "name": self.name_edit.text().strip() or "Алекс",
            "role": self.role_edit.text().strip(),
            "style": self.style_edit.text().strip(),
            "emotion": self.emotion_edit.text().strip(),
            "humor": self.humor_edit.text().strip(),
            "initiative": self.initiative_edit.text().strip(),
            "detail": self.detail_edit.text().strip(),
            "emotion_level": self.emotion_slider.value(),
            "disagreement": self.disagreement_combo.currentText(),
            "custom": self.custom_edit.toPlainText().strip()
        }
