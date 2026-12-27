"""Единственный источник версии приложения и правил сравнения версий."""

import re

APP_VERSION = "6.0.0-alpha1"
GITHUB_REPO = "TurboFiXXX/my-ai-assistant"
GITHUB_LATEST_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
UPDATE_USER_AGENT = f"MyAIAssistant-Updater/{APP_VERSION}"


def version_tuple(value):
    """Преобразует тег/версию в сравнимый кортеж.

    Стабильный релиз считается новее пререлиза с тем же номером:
    6.0.0-alpha1 -> (6, 0, 0, 0), 6.0.0 -> (6, 0, 0, 1).
    Это не даёт «обновиться» с 6.0.0-alpha1 на более старую стабильную 5.1.1.
    """
    text = str(value or "")
    match = re.search(r"(\d+)\.(\d+)\.(\d+)", text)
    if not match:
        raise ValueError(f"Не удалось распознать номер версии: {value}")
    stable = 0 if re.search(r"(alpha|beta|rc|pre|dev)", text, re.IGNORECASE) else 1
    return (*(int(part) for part in match.groups()), stable)
