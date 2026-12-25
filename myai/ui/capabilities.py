"""Окно с фактической картой возможностей приложения."""

from PySide6.QtWidgets import QDialog, QVBoxLayout, QLabel, QPlainTextEdit, QPushButton

from ..capabilities import build_capability_report
from .styles import dialog_stylesheet


class CapabilitiesDialog(QDialog):
    def __init__(self, parent=None, theme="dark"):
        super().__init__(parent)
        self.setWindowTitle("Возможности ассистента")
        self.setMinimumSize(620, 560)
        self.setStyleSheet(dialog_stylesheet(theme))
        layout = QVBoxLayout(self)
        heading = QLabel("Что ассистент действительно умеет в этой версии")
        heading.setObjectName("dialogTitle")
        layout.addWidget(heading)
        body = QPlainTextEdit()
        body.setObjectName("capabilityReport")
        body.setReadOnly(True)
        body.setPlainText(build_capability_report())
        layout.addWidget(body, 1)
        close_button = QPushButton("Закрыть")
        close_button.clicked.connect(self.accept)
        layout.addWidget(close_button)
