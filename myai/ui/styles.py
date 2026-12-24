"""Единые палитры и QSS/HTML-стили для светлой и тёмной тем."""

PALETTES = {
    "light": {
        "sidebar": "#f7f7f8", "main": "#ffffff", "surface": "#ffffff",
        "surface2": "#f0f1f4", "border": "#e5e7eb", "text": "#25262b",
        "muted": "#777b85", "accent": "#6857d9", "accent_hover": "#5847c8",
        "user": "#f3f1fc", "input": "#ffffff", "avatar": "#eeeafd",
        "avatar_text": "#5e50c9", "composer": "#ffffff",
        "code_bg": "#f5f5f9", "code_inline_bg": "#eceaf8",
        "code_border": "#d9dbe6", "pre_text": "#2b2d3a",
        "code_keyword": "#8250df", "code_string": "#0a7d3c",
        "code_comment": "#7a8290", "code_number": "#b45309",
        "code_function": "#1d4ed8", "code_type": "#9a3412",
    },
    "dark": {
        "sidebar": "#17191f", "main": "#212329", "surface": "#252830",
        "surface2": "#2c303a", "border": "#373b46", "text": "#ececf1",
        "muted": "#a0a3ad", "accent": "#a394ff", "accent_hover": "#b6aaff",
        "user": "#30323b", "input": "#252830", "avatar": "#302b4d",
        "avatar_text": "#b3a7ff", "composer": "#212329",
        "code_bg": "#151a25", "code_inline_bg": "#2a3040",
        "code_border": "#394257", "pre_text": "#e6e9f2",
        "code_keyword": "#c792ea", "code_string": "#c3e88d",
        "code_comment": "#7f8c98", "code_number": "#f78c6c",
        "code_function": "#82aaff", "code_type": "#ffcb6b",
    },
}


def palette(theme):
    return PALETTES.get(theme, PALETTES["dark"])


def dialog_stylesheet(theme="dark"):
    c = palette(theme)
    return f"""
        QDialog {{
            background: {c['sidebar']}; color: {c['text']};
            font-family: 'Segoe UI'; font-size: 11pt;
        }}
        QLabel {{ color: {c['text']}; }}
        QLineEdit, QPlainTextEdit, QListWidget, QComboBox {{
            background: {c['main']}; color: {c['text']};
            border: 1px solid {c['border']}; border-radius: 7px; padding: 7px;
        }}
        QListWidget {{ padding: 5px; }}
        QPushButton {{
            background: {c['surface2']}; border: 1px solid {c['border']};
            border-radius: 7px; padding: 8px 12px; color: {c['text']};
        }}
        QPushButton:hover {{ background: {c['surface']}; border: 1px solid {c['accent']}; }}
        QSlider::groove:horizontal {{ height: 6px; background: {c['border']}; border-radius: 3px; }}
        QSlider::handle:horizontal {{
            background: {c['accent']}; width: 14px; margin: -5px 0; border-radius: 7px;
        }}
        QToolTip {{
            background: {c['surface2']}; color: {c['text']};
            border: 1px solid {c['border']}; padding: 6px;
        }}
    """


def markdown_stylesheet(theme="dark"):
    c = palette(theme)
    return f"""
        body {{ color: {c['text']}; line-height: 1.45; }}
        h1, h2, h3 {{ color: {c['text']}; margin-top: 12px; margin-bottom: 6px; }}
        p {{ margin-top: 4px; margin-bottom: 8px; }}
        pre {{
            background-color: {c['code_bg']};
            border: 1px solid {c['code_border']};
            border-radius: 9px;
            padding: 12px;
            margin: 9px 0;
            color: {c['pre_text']};
        }}
        code {{
            background-color: {c['code_inline_bg']};
            color: {c['code_keyword']};
            border-radius: 4px;
            padding: 2px 4px;
        }}
        pre code {{ background-color: transparent; color: {c['pre_text']}; padding: 0; }}
        blockquote {{
            color: {c['muted']};
            border-left: 3px solid {c['accent']};
            margin-left: 4px;
            padding-left: 10px;
        }}
        table {{ border-collapse: collapse; }}
        th {{ background-color: {c['surface2']}; font-weight: bold; }}
        td, th {{ border: 1px solid {c['border']}; padding: 5px 8px; }}
        a {{ color: {c['accent']}; }}
    """


def main_window_stylesheet(theme="dark"):
    c = palette(theme)
    return f"""
        QWidget {{
            font-family: 'Segoe UI';
            font-size: 11pt;
            color: {c['text']};
        }}
        QMainWindow, #central, #mainArea {{ background: {c['main']}; }}
        #sidebar {{
            background: {c['sidebar']};
            border-right: 1px solid {c['border']};
        }}
        #sidebar_toggle_button {{ min-width: 34px; max-width: 34px; }}
        #header {{ min-height: 58px; }}
        #chatTitle {{ padding-right: 10px; }}
        #composerInner {{ min-width: 760px; max-width: 1600px; }}
        #messageInput {{ min-height: 34px; font-size: 11pt; }}
        #sendButton {{ min-width: 104px; }}
        #stopButton {{ min-width: 92px; }}
        #brand {{
            color: {c['text']}; font-size: 20pt; font-weight: 750;
            padding: 8px 8px 18px; letter-spacing: .5px;
        }}
        #newChatButton {{
            background: transparent; color: {c['text']};
            border: 1px solid {c['border']}; border-radius: 11px;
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
            border-radius: 9px; padding: 10px 9px; text-align: left;
        }}
        #historyButton[selected="true"] {{
            background: {c['surface2']}; color: {c['text']};
            border: 1px solid {c['border']};
        }}
        #memoryLabel {{ color: #43b98b; font-size: 8pt; padding: 9px 4px; }}
        #header {{
            background: {c['main']}; border-bottom: 1px solid {c['border']};
        }}
        #chatTitle {{ font-size: 11pt; font-weight: 700; color: {c['text']}; }}
        #status, #hint {{ color: {c['muted']}; font-size: 8pt; }}
        #modelCombo {{
            background: {c['surface2']}; color: {c['text']};
            border: 1px solid {c['border']}; border-radius: 9px;
            padding: 7px 9px; min-height: 22px;
        }}
        #iconButton, #themeButton, #voiceSettingsButton {{
            background: {c['surface2']}; color: {c['text']};
            border: 1px solid {c['border']}; border-radius: 9px;
            padding: 8px 10px;
        }}
        #iconButton:hover, #themeButton:hover, #voiceSettingsButton:hover {{
            border: 1px solid {c['accent']}; background: {c['surface']};
        }}
        #welcomePanel {{ background: transparent; }}
        #welcomeContent {{
            background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
                stop:0 {c['surface']}, stop:1 {c['surface2']});
            border: 1px solid {c['border']}; border-radius: 22px;
        }}
        #welcomeEmblem {{ color: {c['accent']}; font-size: 30pt; padding-top: 2px; }}
        #welcomeTitle {{ color: {c['text']}; font-size: 23pt; font-weight: 750; padding-top: 2px; }}
        #welcomeSubtitle {{ color: {c['muted']}; font-size: 10pt; padding: 0 24px 12px; }}
        #suggestionButton {{
            background: {c['main']}; color: {c['text']};
            border: 1px solid {c['border']}; border-radius: 12px;
            padding: 11px 12px; text-align: left; font-weight: 600;
        }}
        #suggestionButton:hover {{
            background: {c['surface2']}; border: 1px solid {c['accent']};
        }}
        #chatScroll {{ border: none; background: {c['main']}; }}
        #chatScroll QWidget {{ background: {c['main']}; }}
        #messageRow {{ background: transparent; border: none; }}
        #assistantMessage {{ background: transparent; border: none; }}
        #userMessage {{
            background: {c['user']}; border: 1px solid {c['border']};
            border-radius: 17px;
        }}
        #assistantAvatar, #userAvatar {{
            background: {c['avatar']}; color: {c['avatar_text']};
            border: 1px solid {c['border']}; border-radius: 17px;
            font-size: 11pt; font-weight: 800;
        }}
        #messageRole {{ color: {c['muted']}; font-size: 9pt; font-weight: 700; }}
        #messageBody {{
            background: transparent; color: {c['text']};
            border: none; font-size: 11pt;
        }}
        #copyButton {{
            color: {c['muted']}; background: transparent; border: none;
            font-size: 8pt; padding: 4px 7px;
        }}
        #copyButton:hover {{ color: {c['accent']}; }}
        #speakButton {{
            color: {c['muted']}; background: transparent; border: none;
            font-size: 8pt; padding-left: 8px;
        }}
        #speakButton:hover {{ color: {c['accent']}; }}
        #speakButton:disabled {{ color: {c['muted']}; }}
        #composerWrap {{ background: {c['main']}; border: none; }}
        #composerInner {{
            background: {c['input']}; border: 1px solid {c['border']};
            border-radius: 18px;
        }}
        #messageInput {{
            background: transparent; color: {c['text']};
            border: none; padding: 5px 7px;
            selection-background-color: {c['accent']};
        }}
        #messageInput:focus {{ border: none; }}
        #dictateButton, #stopButton {{
            background: transparent; color: {c['muted']};
            border: 1px solid {c['border']}; border-radius: 9px;
            padding: 8px 11px; font-weight: 600;
        }}
        #dictateButton:hover, #stopButton:hover {{
            color: {c['accent']}; border: 1px solid {c['accent']};
        }}
        #dictateButton:disabled, #stopButton:disabled {{ color: {c['muted']}; }}
        #sendButton {{
            background: {c['accent']}; color: #ffffff; border: none;
            border-radius: 10px; padding: 9px 15px; font-weight: 700;
        }}
        #sendButton:hover {{ background: {c['accent_hover']}; }}
        #sendButton:disabled {{ background: {c['surface2']}; color: {c['muted']}; }}
        QScrollBar:vertical {{ background: transparent; width: 9px; margin: 2px; }}
        QScrollBar::handle:vertical {{ background: {c['border']}; border-radius: 4px; min-height: 28px; }}
        QScrollBar::handle:vertical:hover {{ background: {c['muted']}; }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0px; }}
        QToolTip {{
            background: {c['surface2']}; color: {c['text']};
            border: 1px solid {c['border']}; padding: 6px;
        }}
    """
