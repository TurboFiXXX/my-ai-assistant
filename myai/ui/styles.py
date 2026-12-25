"""Premium Frosted Glass theme tokens and Qt styles for My AI Assistant 6.0."""

from PySide6.QtGui import QColor
from PySide6.QtWidgets import QGraphicsDropShadowEffect, QWidget

# A close Windows-native equivalent to the clean, compact ChatGPT typography.
UI_FONT_FAMILY = "'Segoe UI Variable', 'Segoe UI', sans-serif"
UI_FONT_POINT_SIZE = 10.5  # approximately 14 px at 96 DPI

PALETTES = {
    "light": {
        "sidebar": "rgba(235, 242, 249, 224)", "main": "#eaf0f6",
        "surface": "rgba(255, 255, 255, 218)", "surface2": "rgba(239, 245, 251, 232)",
        "border": "rgba(255, 255, 255, 220)", "text": "#243448",
        "muted": "#718398", "accent": "#6d9fc8", "accent_hover": "#568bb9",
        "user": "rgba(218, 233, 246, 230)", "input": "rgba(255, 255, 255, 235)",
        "avatar": "rgba(222, 237, 249, 235)", "avatar_text": "#527fa4",
        "composer": "rgba(245, 249, 253, 235)",
        "code_bg": "#eaf1f7", "code_inline_bg": "#dce8f2",
        "code_border": "#d3e0eb", "pre_text": "#26394c",
        "code_keyword": "#725ca8", "code_string": "#397b68",
        "code_comment": "#7d8c9a", "code_number": "#b47748",
        "code_function": "#416f9f", "code_type": "#9b6849",
        "success": "#287a59", "warning": "#94651b",
        "error": "#bd4650", "neutral": "#7b8b9b",
    },
    "dark": {
        "sidebar": "rgba(31, 43, 58, 232)", "main": "#182433",
        "surface": "rgba(49, 66, 85, 218)", "surface2": "rgba(59, 79, 100, 220)",
        "border": "rgba(195, 216, 235, 78)", "text": "#e8f0f7",
        "muted": "#a5b6c7", "accent": "#91bce0", "accent_hover": "#afd0eb",
        "user": "rgba(62, 86, 109, 218)", "input": "rgba(42, 59, 77, 238)",
        "avatar": "rgba(68, 94, 119, 230)", "avatar_text": "#c5e0f5",
        "composer": "rgba(34, 49, 65, 238)",
        "code_bg": "#1b2938", "code_inline_bg": "#2b4054",
        "code_border": "#40576d", "pre_text": "#e1edf7",
        "code_keyword": "#c5a9ed", "code_string": "#b7dcae",
        "code_comment": "#91a4b5", "code_number": "#e8ad83",
        "code_function": "#9dc8f0", "code_type": "#e5c28e",
        "success": "#79c7a6", "warning": "#e6bd72",
        "error": "#ef9298", "neutral": "#a5b6c7",
    },
}


def palette(theme):
    return PALETTES.get(theme, PALETTES["dark"])


def apply_frosted_shadow(widget, theme="dark", strength="normal"):
    """Добавляет мягкую глубину стеклянной поверхности без тяжёлых эффектов размытия."""
    effect = QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(30 if strength == "soft" else 22)
    effect.setOffset(0, 7 if strength == "soft" else 4)
    effect.setColor(QColor(28, 48, 68, 34 if theme == "light" else 82))
    widget.setProperty("frostedShadowStrength", strength)
    widget.setGraphicsEffect(effect)
    return effect


def refresh_frosted_shadows(root, theme="dark"):
    """Обновляет оттенок теней после переключения светлой/тёмной темы."""
    widgets = [root, *root.findChildren(QWidget)]
    for widget in widgets:
        strength = widget.property("frostedShadowStrength")
        if strength:
            apply_frosted_shadow(widget, theme, str(strength))


def dialog_stylesheet(theme="dark"):
    c = palette(theme)
    return f"""
        QDialog {{
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 {c['main']}, stop:0.55 {c['sidebar']}, stop:1 {c['main']});
            color: {c['text']}; font-family: {UI_FONT_FAMILY}; font-size: {UI_FONT_POINT_SIZE}pt;
        }}
        QDialog QWidget {{ font-family: {UI_FONT_FAMILY}; font-size: {UI_FONT_POINT_SIZE}pt; }}
        QDialog QWidget#settingsPage {{
            background: {c['surface']}; color: {c['text']};
            border: 1px solid {c['border']}; border-radius: 16px;
        }}
        QDialog QFrame#glassCard {{
            background: {c['surface']}; border: 1px solid {c['border']};
            border-radius: 16px;
        }}
        QLabel {{ color: {c['text']}; }}
        QLabel#mutedLabel, QLabel#dialogDescription {{ color: {c['muted']}; }}
        QLabel#dialogTitle {{
            color: {c['text']}; font-size: 16pt; font-weight: 650;
            padding-bottom: 2px;
        }}
        QLineEdit, QPlainTextEdit, QTextEdit, QTextBrowser, QListWidget,
        QComboBox, QSpinBox, QDoubleSpinBox {{
            background: {c['surface']}; color: {c['text']};
            border: 1px solid {c['border']}; border-radius: 12px; padding: 9px 11px;
            selection-background-color: {c['accent']};
        }}
        QLineEdit:focus, QPlainTextEdit:focus, QTextEdit:focus, QTextBrowser:focus,
        QComboBox:focus, QSpinBox:focus, QDoubleSpinBox:focus {{
            border: 1px solid {c['accent']};
        }}
        QLineEdit:read-only {{ background: {c['surface2']}; color: {c['muted']}; }}
        QLineEdit::placeholder {{ color: {c['muted']}; }}
        QListWidget {{ padding: 7px; outline: none; }}
        QListWidget::item {{ padding: 10px 11px; border-radius: 9px; margin: 2px 0; }}
        QListWidget::item:hover {{ background: {c['surface2']}; }}
        QListWidget::item:selected {{ background: {c['user']}; color: {c['text']}; border: 1px solid {c['accent']}; }}
        QPushButton {{
            background: {c['surface2']}; border: 1px solid {c['border']};
            border-radius: 12px; padding: 9px 15px; color: {c['text']};
            min-height: 18px; font-weight: 600;
        }}
        QPushButton[primary="true"] {{
            background: {c['accent']}; color: #183047;
            border: 1px solid transparent; font-weight: 700;
        }}
        QPushButton[primary="true"]:hover {{ background: {c['accent_hover']}; }}
        QPushButton[quiet="true"] {{ background: transparent; border-color: transparent; }}
        QPushButton:hover {{ background: {c['surface']}; border: 1px solid {c['accent']}; }}
        QPushButton:pressed {{ background: {c['user']}; }}
        QPushButton:disabled {{ color: {c['muted']}; background: {c['main']}; }}
        QTabWidget::pane {{
            background: {c['surface']}; border: 1px solid {c['border']};
            border-radius: 15px; top: -1px; padding: 5px;
        }}
        QTabWidget QWidget#settingsPage {{
            border: none; border-radius: 11px; background: transparent;
        }}
        QTabWidget::tab-bar {{ left: 3px; }}
        QDialog QScrollArea, QDialog QScrollArea > QWidget > QWidget {{
            background: transparent; border: none;
        }}
        QDialog QPlainTextEdit, QDialog QTextEdit, QDialog QTextBrowser {{
            line-height: 1.35;
        }}
        QTabBar::tab {{
            color: {c['muted']}; background: transparent; padding: 10px 15px;
            border: 1px solid transparent; border-top-left-radius: 9px;
            border-top-right-radius: 9px; margin-right: 3px;
        }}
        QTabBar::tab:selected {{
            color: {c['text']}; background: {c['surface2']};
            border: 1px solid {c['border']}; border-bottom-color: {c['surface2']};
        }}
        QTableWidget, QTreeWidget, QTableView {{
            background: {c['surface']}; alternate-background-color: {c['surface2']};
            color: {c['text']}; gridline-color: {c['border']};
            border: 1px solid {c['border']}; border-radius: 12px;
            selection-background-color: {c['user']}; outline: none;
        }}
        QTableWidget::item, QTreeWidget::item {{ padding: 7px; }}
        QTableWidget::item:selected, QTreeWidget::item:selected {{
            background: {c['user']}; color: {c['text']};
        }}
        QHeaderView {{ background: transparent; }}
        QHeaderView::section {{
            background: {c['surface2']}; color: {c['text']};
            border: none; border-bottom: 1px solid {c['border']};
            padding: 8px; font-weight: 600;
        }}
        QMessageBox {{
            background: {c['main']}; color: {c['text']};
        }}
        QFileDialog {{
            background: {c['main']}; color: {c['text']};
        }}
        QGroupBox {{
            color: {c['text']}; background: {c['surface']};
            border: 1px solid {c['border']};
            border-radius: 14px; margin-top: 12px; padding: 15px 11px 10px;
        }}
        QGroupBox::title {{ subcontrol-origin: margin; left: 12px; padding: 0 5px; }}
        QDialogButtonBox {{ button-layout: 0; }}
        QDialogButtonBox QPushButton {{ min-width: 88px; }}
        QDialogButtonBox QPushButton[primary="true"] {{
            background: {c['accent']}; color: #183047;
            border: 1px solid transparent; font-weight: 700;
        }}
        QDialogButtonBox QPushButton[primary="true"]:hover {{
            background: {c['accent_hover']};
        }}
        QProgressBar {{
            background: {c['surface2']}; color: {c['text']};
            border: 1px solid {c['border']}; border-radius: 7px;
            text-align: center; min-height: 12px;
        }}
        QProgressBar::chunk {{ background: {c['accent']}; border-radius: 6px; }}
        QCheckBox, QRadioButton {{ color: {c['text']}; spacing: 8px; }}
        QCheckBox:hover, QRadioButton:hover {{ color: {c['accent_hover']}; }}
        QSlider::groove:vertical {{ width: 6px; background: {c['border']}; border-radius: 3px; }}
        QSlider::handle:vertical {{
            background: {c['accent']}; height: 14px; margin: 0 -5px; border-radius: 7px;
        }}
        QComboBox QAbstractItemView {{
            background: {c['surface2']}; color: {c['text']};
            selection-background-color: {c['user']}; border: 1px solid {c['border']};
        }}
        QSlider::groove:horizontal {{ height: 6px; background: {c['border']}; border-radius: 3px; }}
        QSlider::handle:horizontal {{
            background: {c['accent']}; width: 14px; margin: -5px 0; border-radius: 7px;
        }}
        QToolButton {{
            color: {c['text']}; background: transparent;
            border: 1px solid transparent; border-radius: 9px; padding: 6px 9px;
        }}
        QToolButton:hover {{
            background: {c['surface2']}; border: 1px solid {c['border']};
        }}
        QMenu {{
            background: {c['surface2']}; color: {c['text']};
            border: 1px solid {c['border']}; border-radius: 11px; padding: 5px;
        }}
        QMenu::item {{ padding: 7px 24px 7px 12px; border-radius: 7px; }}
        QMenu::item:selected {{ background: {c['user']}; color: {c['text']}; }}
        QScrollBar:vertical {{
            background: transparent; width: 9px; margin: 3px 1px;
        }}
        QScrollBar::handle:vertical {{
            background: {c['border']}; min-height: 28px; border-radius: 4px;
        }}
        QScrollBar::handle:vertical:hover {{ background: {c['accent']}; }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
        QScrollBar:horizontal {{
            background: transparent; height: 9px; margin: 1px 3px;
        }}
        QScrollBar::handle:horizontal {{
            background: {c['border']}; min-width: 28px; border-radius: 4px;
        }}
        QScrollBar::handle:horizontal:hover {{ background: {c['accent']}; }}
        QScrollBar::add-line:horizontal, QScrollBar::sub-line:horizontal {{ width: 0; }}
        QSplitter::handle {{ background: {c['border']}; }}
        QSplitter::handle:hover {{ background: {c['accent']}; }}
        QCheckBox::indicator, QRadioButton::indicator {{
            width: 15px; height: 15px; border-radius: 5px;
            background: {c['surface']}; border: 1px solid {c['border']};
        }}
        QCheckBox::indicator:checked, QRadioButton::indicator:checked {{
            background: {c['accent']}; border: 1px solid {c['accent']};
        }}
        QToolTip {{
            background: {c['surface2']}; color: {c['text']};
            border: 1px solid {c['border']}; padding: 7px; border-radius: 7px;
        }}
    """


def markdown_stylesheet(theme="dark"):
    c = palette(theme)
    return f"""
        body {{ font-family: {UI_FONT_FAMILY}; font-size: {UI_FONT_POINT_SIZE}pt; color: {c['text']}; line-height: 1.55; }}
        h1, h2, h3 {{ font-family: {UI_FONT_FAMILY}; color: {c['text']}; margin-top: 13px; margin-bottom: 7px; }}
        p {{ margin-top: 4px; margin-bottom: 9px; }}
        pre {{
            background-color: {c['code_bg']}; border: 1px solid {c['code_border']};
            border-radius: 12px; padding: 13px; margin: 10px 0; color: {c['pre_text']};
        }}
        code {{
            background-color: {c['code_inline_bg']}; color: {c['code_keyword']};
            border-radius: 5px; padding: 2px 5px;
        }}
        pre code {{ background-color: transparent; color: {c['pre_text']}; padding: 0; }}
        blockquote {{
            color: {c['muted']}; border-left: 3px solid {c['accent']};
            margin-left: 4px; padding-left: 11px;
        }}
        table {{ border-collapse: collapse; }}
        th {{ background-color: {c['surface2']}; font-weight: bold; }}
        td, th {{ border: 1px solid {c['code_border']}; padding: 6px 9px; }}
        a {{ color: {c['accent']}; }}
    """


def main_window_stylesheet(theme="dark"):
    c = palette(theme)
    backdrop = (
        "qlineargradient(x1:0, y1:0, x2:1, y2:1, "
        "stop:0 #edf3f8, stop:0.52 #e4edf5, stop:1 #dce8f2)"
        if theme == "light"
        else "qlineargradient(x1:0, y1:0, x2:1, y2:1, "
        "stop:0 #1d2b3b, stop:0.52 #172536, stop:1 #22364a)"
    )
    return f"""
        QWidget {{
            font-family: {UI_FONT_FAMILY}; font-size: {UI_FONT_POINT_SIZE}pt; color: {c['text']};
        }}
        QMainWindow, #central {{ background: {backdrop}; }}
        #mainArea {{ background: transparent; }}
        #sidebar {{
            background: {c['sidebar']}; border-right: 1px solid {c['border']};
        }}
        #sidebar_toggle_button {{ min-width: 34px; max-width: 34px; }}
        #header {{
            min-height: 62px; background: {c['surface']};
            border-bottom: 1px solid {c['border']};
        }}
        #welcomeContent {{
            background: {c['surface']}; border: 1px solid {c['border']};
            border-radius: 26px;
        }}
        QPlainTextEdit#capabilityReport {{
            background: {c['surface2']}; border: 1px solid {c['border']};
            border-radius: 13px; padding: 13px; line-height: 1.4;
        }}
        #chatTitle {{ padding-right: 10px; font-size: 11pt; font-weight: 700; color: {c['text']}; }}
        #status, #hint {{ color: {c['muted']}; font-size: 8pt; }}
        #composerInner {{ min-width: 0px; max-width: 1040px; }}
        #messageInput {{ min-height: 34px; font-size: {UI_FONT_POINT_SIZE}pt; }}
        #attachmentBar {{ background: transparent; border: none; }}
        #attachmentCount {{ color: {c['muted']}; font-size: 8pt; font-weight: 650; }}
        #attachmentChip, #clearAttachmentsButton {{
            background: {c['surface2']}; color: {c['text']};
            border: 1px solid {c['border']}; border-radius: 9px;
            padding: 5px 9px; font-size: 8pt;
        }}
        #attachmentChip:hover, #clearAttachmentsButton:hover {{
            border: 1px solid {c['accent']}; background: {c['user']};
        }}
        #sendButton {{ min-width: 104px; }}
        #stopButton {{ min-width: 92px; }}
        #brand {{
            color: {c['text']}; font-size: 19pt; font-weight: 750;
            padding: 8px 8px 18px; letter-spacing: .4px;
        }}
        #newChatButton {{
            background: {c['surface']}; color: {c['text']};
            border: 1px solid {c['border']}; border-radius: 13px;
            padding: 11px 12px; text-align: left; font-weight: 600;
        }}
        #newChatButton:hover, #historyButton:hover {{
            background: {c['surface2']}; border: 1px solid {c['accent']};
        }}
        #sectionLabel {{
            color: {c['muted']}; font-size: 8pt; font-weight: 700;
            padding: 12px 6px 3px; letter-spacing: 1px;
        }}
        #historyScroll {{ border: none; background: transparent; }}
        #historyScroll QWidget {{ background: transparent; }}
        #historyButton {{
            background: transparent; color: {c['muted']}; border: 1px solid transparent;
            border-radius: 10px; padding: 10px 9px; text-align: left;
        }}
        #historyButton[selected="true"] {{
            background: {c['surface2']}; color: {c['text']};
            border: 1px solid {c['border']};
        }}
        #memoryLabel {{ color: {c['success']}; font-size: 8pt; padding: 9px 4px; }}
        #modelCombo {{
            background: {c['surface2']}; color: {c['text']};
            border: 1px solid {c['border']}; border-radius: 11px;
            padding: 7px 10px; min-height: 22px;
        }}
        #iconButton, #themeButton, #voiceSettingsButton {{
            background: {c['surface2']}; color: {c['text']};
            border: 1px solid {c['border']}; border-radius: 11px; padding: 8px 11px;
        }}
        #iconButton:hover, #themeButton:hover, #voiceSettingsButton:hover {{
            border: 1px solid {c['accent']}; background: {c['surface']};
        }}
        #welcomePanel {{ background: transparent; }}
        #welcomeContent {{
            background: {c['surface']}; border: 1px solid {c['border']};
            border-radius: 26px;
        }}
        #welcomeEmblem {{ color: {c['accent']}; font-size: 30pt; padding-top: 2px; }}
        #welcomeTitle {{ color: {c['text']}; font-size: 23pt; font-weight: 750; padding-top: 2px; }}
        #welcomeSubtitle {{ color: {c['muted']}; font-size: 10pt; padding: 0 24px 12px; }}
        #suggestionButton {{
            background: {c['surface2']}; color: {c['text']};
            border: 1px solid {c['border']}; border-radius: 14px;
            padding: 11px 12px; text-align: left; font-weight: 600;
        }}
        #suggestionButton:hover {{
            background: {c['surface']}; border: 1px solid {c['accent']};
        }}
        #chatScroll {{ border: none; background: transparent; }}
        #chatScroll QWidget {{ background: transparent; }}
        #messageRow {{ background: transparent; border: none; }}
        #assistantMessage {{
            background: {c['surface']}; border: 1px solid {c['border']};
            border-radius: 19px;
        }}
        #userMessage {{
            background: {c['user']}; border: 1px solid {c['border']}; border-radius: 19px;
        }}
        #assistantAvatar, #userAvatar {{
            background: {c['avatar']}; color: {c['avatar_text']};
            border: 1px solid {c['border']}; border-radius: 17px;
            font-size: 11pt; font-weight: 800;
        }}
        #messageRole {{ color: {c['muted']}; font-size: 9pt; font-weight: 700; }}
        #messageBody {{
            background: transparent; color: {c['text']}; border: none; font-size: 10pt;
        }}
        #copyButton, #speakButton {{
            color: {c['muted']}; background: transparent;
            border: 1px solid transparent; border-radius: 9px;
            font-size: 8pt; padding: 5px 9px; min-height: 20px;
        }}
        #copyButton:hover, #speakButton:hover {{
            color: {c['accent']}; background: {c['surface2']};
            border: 1px solid {c['border']};
        }}
        #copyButton:pressed, #speakButton:pressed {{
            background: {c['user']};
        }}
        #copyButton:disabled, #speakButton:disabled {{
            color: {c['muted']};
        }}
        #composerWrap {{ background: transparent; border: none; }}
        #composerInner {{
            background: {c['input']}; border: 1px solid {c['border']}; border-radius: 22px;
        }}
        #messageInput {{
            background: transparent; color: {c['text']}; border: none; padding: 5px 7px;
            selection-background-color: {c['accent']};
        }}
        #messageInput:focus {{ border: none; }}
        #dictateButton, #stopButton {{
            background: transparent; color: {c['muted']};
            border: 1px solid {c['border']}; border-radius: 11px;
            padding: 8px 11px; font-weight: 600;
        }}
        #dictateButton:hover, #stopButton:hover {{
            color: {c['accent']}; border: 1px solid {c['accent']};
        }}
        #dictateButton:disabled, #stopButton:disabled {{ color: {c['muted']}; }}
        #sendButton {{
            background: {c['accent']}; color: #183047; border: 1px solid transparent;
            border-radius: 12px; padding: 9px 15px; font-weight: 700;
        }}
        #sendButton:hover {{ background: {c['accent_hover']}; }}
        #sendButton:disabled {{ background: {c['surface2']}; color: {c['muted']}; }}
        QScrollBar:vertical {{ background: transparent; width: 9px; margin: 2px; }}
        QScrollBar::handle:vertical {{ background: {c['border']}; border-radius: 4px; min-height: 28px; }}
        QScrollBar::handle:vertical:hover {{ background: {c['muted']}; }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
        QToolTip {{
            background: {c['surface2']}; color: {c['text']};
            border: 1px solid {c['border']}; padding: 7px;
        }}
    """
