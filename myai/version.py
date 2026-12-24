"""Единственный источник версии приложения и правил сравнения версий."""

import re

APP_VERSION = "5.2.0-alpha1"
GITHUB_REPO = "TurboFiXXX/my-ai-assistant"
GITHUB_LATEST_API = f"https://api.github.com/repos/{GITHUB_REPO}/releases/latest"
UPDATE_USER_AGENT = f"MyAIAssistant-Updater/{APP_VERSION}"

_VERSION_RE = re.compile(
    r"(?<!\d)(\d+)\.(\d+)\.(\d+)(.*)$",
    re.IGNORECASE,
)
_PRERELEASE_RE = re.compile(
    r"[-_.]?(dev|pre|alpha|beta|rc)(?:[-_.]?(\d+))?(?:\+[0-9A-Za-z.-]+)?",
    re.IGNORECASE,
)
_PRERELEASE_ORDER = {
    "dev": 0,
    "pre": 1,
    "alpha": 2,
    "beta": 3,
    "rc": 4,
}


def version_tuple(value):
    """Преобразует версию в кортеж для корректного сравнения обновлений.

    Порядок для одинаковых major.minor.patch:
    dev < pre < alpha < beta < rc < stable.
    Числовые номера пререлизов сравниваются отдельно:
    alpha1 < alpha2 < beta1 < rc1 < stable.
    """
    text = str(value or "").strip()
    match = _VERSION_RE.search(text)
    if not match:
        raise ValueError(f"Не удалось распознать номер версии: {value}")

    major, minor, patch = (int(part) for part in match.groups()[:3])
    suffix = match.group(4).strip()
    if suffix.casefold() == ".exe":
        suffix = ""
    if not suffix:
        return major, minor, patch, 5, 0

    prerelease = _PRERELEASE_RE.fullmatch(suffix)
    if not prerelease:
        raise ValueError(f"Неподдерживаемый суффикс версии: {value}")

    stage = prerelease.group(1).lower()
    number = int(prerelease.group(2) or 0)
    return major, minor, patch, _PRERELEASE_ORDER[stage], number
