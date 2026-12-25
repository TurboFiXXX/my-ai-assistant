"""Карточка сообщения с рендером Markdown, подсветкой кода и потоковым выводом."""

import re

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QFont, QTextCursor, QTextCharFormat, QColor, QAction, QSyntaxHighlighter
from PySide6.QtWidgets import (
    QFrame, QWidget, QHBoxLayout, QVBoxLayout, QLabel, QToolButton,
    QMenu, QTextEdit, QSizePolicy, QApplication,
)

from ..core.text_utils import extract_code_blocks
from .styles import apply_frosted_shadow, markdown_stylesheet, palette


class CodeSyntaxHighlighter(QSyntaxHighlighter):
    """Подсветка синтаксиса для блоков кода в отрендеренном Markdown."""

    def __init__(self, document, theme_colors=None, theme="dark"):
        super().__init__(document)
        self.theme_colors = theme_colors or palette(theme)
        self.rules = []
        self._build_rules()

    def set_theme(self, theme):
        self.theme_colors = palette(theme)
        self.rules = []
        self._build_rules()
        self.rehighlight()

    def _format(self, color, bold=False, italic=False):
        fmt = QTextCharFormat()
        fmt.setForeground(QColor(color))
        if bold:
            fmt.setFontWeight(QFont.Bold)
        if italic:
            fmt.setFontItalic(True)
        return fmt

    def _build_rules(self):
        p = self.theme_colors
        patterns = [
            (r'\b(class|def|return|if|elif|else|for|while|in|import|from|as|try|except|finally|with|pass|break|continue|lambda|yield|async|await|raise|global|nonlocal|assert|del|not|and|or|is|True|False|None|print|const|let|var|function|new|this|export|default|switch|case|throw|catch|public|private|static|void|int|string|bool|auto|using|namespace|include|SELECT|FROM|WHERE|INSERT|UPDATE|DELETE|CREATE|TABLE)\b', p["code_keyword"], True, False),
            (r'"[^"\\]*(?:\\.[^"\\]*)*"|\'[^\'\\]*(?:\\.[^\'\\]*)*\'|`[^`]*`', p["code_string"], False, False),
            (r'#[^\n]*|//[^\n]*|/\*.*?\*/', p["code_comment"], False, True),
            (r'\b\d+(?:\.\d+)?\b', p["code_number"], False, False),
            (r'\b[A-Za-z_]\w*(?=\s*\()', p["code_function"], False, False),
        ]
        self.rules = [(re.compile(pattern), self._format(color, bold, italic))
                      for pattern, color, bold, italic in patterns]

    def highlightBlock(self, text):
        char_format = self.currentBlock().charFormat()
        block_format = self.currentBlock().blockFormat()
        is_code = char_format.fontFixedPitch() or block_format.leftMargin() >= 12
        if not is_code:
            return
        for pattern, fmt in self.rules:
            for match in pattern.finditer(text):
                self.setFormat(match.start(), match.end() - match.start(), fmt)


class MessageCard(QFrame):
    """Карточка сообщения с выравниванием, копированием и потоковым режимом."""

    def __init__(self, role, content="", on_speak=None, theme="dark"):
        super().__init__()
        self.role = role
        self.theme = theme
        self.setObjectName("messageRow")
        self.setFrameShape(QFrame.NoFrame)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMinimumHeight(0)

        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 3, 0, 3)
        outer.setSpacing(12)

        self.avatar = QLabel("✦" if role == "assistant" else "Я")
        self.avatar.setObjectName("assistantAvatar" if role == "assistant" else "userAvatar")
        self.avatar.setAlignment(Qt.AlignCenter)
        self.avatar.setFixedSize(34, 34)

        content_wrap = QWidget()
        content_wrap.setObjectName("assistantMessage" if role == "assistant" else "userMessage")
        if role == "user":
            apply_frosted_shadow(content_wrap, theme)
        content_wrap.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        content_wrap.setMaximumWidth(1100 if role == "assistant" else 680)
        content_layout = QVBoxLayout(content_wrap)
        content_layout.setContentsMargins(14 if role == "user" else 2, 9, 14 if role == "user" else 2, 9)
        content_layout.setSpacing(6)

        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 0, 0)
        self.role_label = QLabel("Алекс" if role == "assistant" else "Вы")
        self.role_label.setObjectName("messageRole")
        top.addWidget(self.role_label)
        top.addStretch(1)

        self.copy_button = QToolButton()
        self.copy_button.setText("Копировать")
        self.copy_button.setObjectName("copyButton")
        self.copy_button.setCursor(Qt.PointingHandCursor)
        self.copy_button.clicked.connect(self.copy_content)
        top.addWidget(self.copy_button)

        self.code_button = QToolButton()
        self.code_button.setText("Копировать код")
        self.code_button.setObjectName("copyButton")
        self.code_button.setCursor(Qt.PointingHandCursor)
        self.code_button.setPopupMode(QToolButton.InstantPopup)
        self.code_menu = QMenu(self.code_button)
        self.code_button.setMenu(self.code_menu)
        self.code_button.setVisible(False)
        top.addWidget(self.code_button)

        self.speak_button = None
        if role == "assistant":
            self.speak_button = QToolButton()
            self.speak_button.setText("◖ Озвучить")
            self.speak_button.setObjectName("speakButton")
            self.speak_button.setCursor(Qt.PointingHandCursor)
            self.speak_button.setEnabled(bool(content.strip()))
            self.speak_button.clicked.connect(lambda: on_speak(self) if on_speak else None)
            top.addWidget(self.speak_button)
        content_layout.addLayout(top)

        self.body = QTextEdit()
        self.body.setReadOnly(True)
        self.body.setAcceptRichText(True)
        self.body.setFrameShape(QFrame.NoFrame)
        self.body.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.body.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.body.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.body.setLineWrapMode(QTextEdit.WidgetWidth)
        self.body.setObjectName("messageBody")
        self.body.document().setDefaultStyleSheet(markdown_stylesheet(theme))
        self.code_highlighter = CodeSyntaxHighlighter(self.body.document(), theme=theme)
        self.body.setMarkdown(content)
        self.refresh_code_menu(content)
        self.body.document().contentsChanged.connect(self.adjust_height)
        content_layout.addWidget(self.body)

        if role == "user":
            outer.addStretch(1)
            outer.addWidget(content_wrap, 0, Qt.AlignRight)
            outer.addWidget(self.avatar, 0, Qt.AlignTop)
        else:
            outer.addWidget(self.avatar, 0, Qt.AlignTop)
            outer.addWidget(content_wrap, 1)

        self.content_wrap = content_wrap
        self.adjust_height()

    def apply_theme(self, theme):
        self.theme = theme
        if self.role == "user":
            apply_frosted_shadow(self.content_wrap, theme)
        self.body.document().setDefaultStyleSheet(markdown_stylesheet(theme))
        self.code_highlighter.set_theme(theme)
        self.adjust_height()

    def set_content(self, content):
        self.body.setMarkdown(content)
        self.refresh_code_menu(content)
        if self.speak_button:
            self.speak_button.setEnabled(bool(content.strip()))
        self.adjust_height()

    def append_content(self, text):
        """Потоковый вывод: дописываем plain text без повторного Markdown-парсинга."""
        cursor = self.body.textCursor()
        cursor.movePosition(QTextCursor.End)
        cursor.insertText(text)
        self.body.setTextCursor(cursor)
        if self.speak_button:
            self.speak_button.setEnabled(True)
        self.adjust_height()

    def refresh_code_menu(self, markdown_text):
        blocks = extract_code_blocks(markdown_text)
        self.code_menu.clear()
        for index, (language, source) in enumerate(blocks, start=1):
            language = language.strip() or "текст"
            source = source.rstrip("\n")
            action = QAction(f"Блок {index} · {language}", self.code_menu)
            action.triggered.connect(
                lambda checked=False, value=source: QApplication.clipboard().setText(value)
            )
            self.code_menu.addAction(action)
        self.code_button.setVisible(bool(blocks))

    def plain_content(self):
        return self.body.toPlainText()

    def copy_content(self):
        QApplication.clipboard().setText(self.plain_content())

    def adjust_height(self):
        width = max(160, self.body.viewport().width())
        document = self.body.document()
        document.setTextWidth(width)
        doc_height = int(document.documentLayout().documentSize().height() + 0.5)
        target_height = max(30, doc_height + 8)
        if self.body.height() != target_height:
            self.body.setFixedHeight(target_height)
        self.updateGeometry()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        QTimer.singleShot(0, self.adjust_height)
