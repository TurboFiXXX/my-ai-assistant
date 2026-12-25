"""Поиск по старым чатам с переходом к исходному разговору."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QListWidgetItem, QPushButton,
)

from .styles import dialog_stylesheet


class HistorySearchDialog(QDialog):
    def __init__(self, parent, theme="dark"):
        super().__init__(parent)
        self.setWindowTitle("Поиск по истории разговоров")
        self.setMinimumSize(680, 460)
        self.setStyleSheet(dialog_stylesheet(theme))
        self.parent_window = parent
        self.results = []
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 22, 24, 22)
        layout.setSpacing(14)

        title = QLabel("Поиск по истории")
        title.setObjectName("dialogTitle")
        layout.addWidget(title)

        intro = QLabel("Ищи слова или фразы в названиях чатов и сообщениях. Данные остаются в локальной базе приложения.")
        intro.setWordWrap(True)
        intro.setObjectName("dialogDescription")
        layout.addWidget(intro)

        self.query = QLineEdit()
        self.query.setPlaceholderText("Например: Home Assistant, ESP32, практика…")
        layout.addWidget(self.query)
        self.list = QListWidget()
        layout.addWidget(self.list, 1)

        buttons = QHBoxLayout()
        self.import_btn = QPushButton("Импортировать архив JSON")
        self.open_btn = QPushButton("Открыть выбранный чат")
        self.open_btn.setProperty("primary", True)
        close_btn = QPushButton("Закрыть")
        buttons.addWidget(self.import_btn)
        buttons.addWidget(self.open_btn)
        buttons.addStretch(1)
        buttons.addWidget(close_btn)
        layout.addLayout(buttons)

        self.query.textChanged.connect(self.search)
        self.open_btn.clicked.connect(self.open_selected)
        import_handler = getattr(self.parent_window, "import_conversation_archive", None)
        self.import_btn.setEnabled(callable(import_handler))
        if callable(import_handler):
            self.import_btn.clicked.connect(import_handler)
        self.list.itemDoubleClicked.connect(lambda _item: self.open_selected())
        close_btn.clicked.connect(self.reject)

    def search(self):
        term = self.query.text().strip()
        if self.parent_window is None or not hasattr(self.parent_window, "database"):
            return
        self.list.clear()
        self.results = []
        if len(term) < 2:
            return
        rows = self.parent_window.database.search_history(term)
        seen = set()
        for conv_id, title, role, content, created in rows:
            if conv_id in seen:
                continue
            seen.add(conv_id)
            snippet = " ".join(content.split())
            pos = snippet.casefold().find(term.casefold())
            if pos >= 0:
                start = max(0, pos - 65)
                snippet = ("…" if start else "") + snippet[start:pos + len(term) + 115] + "…"
            else:
                snippet = snippet[:180]
            date = (created or "").replace("T", " ")[:16]
            self.results.append(conv_id)
            item = QListWidgetItem(f"{title or 'Без названия'}  ·  {date}\n{role}: {snippet}")
            item.setData(Qt.UserRole, conv_id)
            self.list.addItem(item)

    def open_selected(self):
        item = self.list.currentItem()
        if self.parent_window is None or not hasattr(self.parent_window, "database"):
            return
        if not item:
            return
        conv_id = item.data(Qt.UserRole)
        title = self.parent_window.database.get_conversation_title(conv_id)
        if title is not None:
            self.parent_window.open_conversation(conv_id, title)
            self.accept()
