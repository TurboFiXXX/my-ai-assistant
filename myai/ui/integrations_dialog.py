"""Окно центра интеграций My AI Assistant 6.0."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QFrame, QScrollArea, QWidget,
)

from ..core.integrations import list_integrations, STATUS_LABELS
from .styles import palette


class IntegrationsDialog(QDialog):
    """Показывает каталог интеграций и их фактический статус."""

    def __init__(self, parent=None, theme="dark"):
        super().__init__(parent)
        self.theme = theme
        colors = palette(theme)
        self.setWindowTitle("Центр интеграций")
        self.setMinimumSize(680, 560)
        self.resize(760, 650)
        self.setStyleSheet(f"""
            QDialog {{ background: {colors['main']}; color: {colors['text']}; }}
            QLabel {{ color: {colors['text']}; }}
            QFrame#integrationCard {{
                background: {colors['surface']};
                border: 1px solid {colors['border']};
                border-radius: 16px;
            }}
            QPushButton {{
                background: {colors['surface2']}; color: {colors['text']};
                border: 1px solid {colors['border']}; border-radius: 10px;
                padding: 8px 14px;
            }}
            QPushButton:hover {{ border-color: {colors['accent']}; }}
        """)

        root = QVBoxLayout(self)
        root.setContentsMargins(22, 20, 22, 20)
        root.setSpacing(12)

        heading = QLabel("Центр интеграций")
        heading.setStyleSheet("font-size: 20pt; font-weight: 700;")
        root.addWidget(heading)

        intro = QLabel(
            "Подключения и инструменты Алекса в одном месте. "
            "Статус отражает фактическую готовность функции, а не планы."
        )
        intro.setWordWrap(True)
        intro.setStyleSheet(f"color: {colors['muted']};")
        root.addWidget(intro)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.NoFrame)
        body = QWidget()
        cards = QVBoxLayout(body)
        cards.setContentsMargins(2, 4, 8, 4)
        cards.setSpacing(10)

        for integration in list_integrations():
            card = QFrame()
            card.setObjectName("integrationCard")
            layout = QVBoxLayout(card)
            layout.setContentsMargins(16, 13, 16, 13)
            layout.setSpacing(5)

            top = QHBoxLayout()
            name = QLabel(integration.name)
            name.setStyleSheet("font-size: 11pt; font-weight: 700;")
            status = QLabel(STATUS_LABELS.get(integration.status, integration.status))
            status.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            status.setStyleSheet(
                f"color: {colors['accent']}; font-weight: 600;"
            )
            top.addWidget(name)
            top.addStretch(1)
            top.addWidget(status)
            layout.addLayout(top)

            description = QLabel(integration.description)
            description.setWordWrap(True)
            layout.addWidget(description)

            details = QLabel(integration.details)
            details.setWordWrap(True)
            details.setStyleSheet(f"color: {colors['muted']}; font-size: 9pt;")
            layout.addWidget(details)
            cards.addWidget(card)

        cards.addStretch(1)
        scroll.setWidget(body)
        root.addWidget(scroll, 1)

        footer = QHBoxLayout()
        footer.addStretch(1)
        close_button = QPushButton("Закрыть")
        close_button.clicked.connect(self.accept)
        footer.addWidget(close_button)
        root.addLayout(footer)
