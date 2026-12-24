"""Утилиты нормализации, поиска дублей и работы с Markdown."""

import difflib
import re
import unicodedata


def normalize_memory_text(value):
    """Нормализация для безопасного поиска точных дублей."""
    value = unicodedata.normalize("NFKC", str(value or "")).casefold()
    value = re.sub(r"[^\w\s]", " ", value, flags=re.UNICODE)
    return " ".join(value.split())


def memory_similarity(a, b):
    """Оценка текстового сходства; используется только для подсказок, не для удаления."""
    aa, bb = normalize_memory_text(a), normalize_memory_text(b)
    if not aa or not bb:
        return 0.0
    return difflib.SequenceMatcher(None, aa, bb).ratio()


def extract_code_blocks(markdown_text):
    """Возвращает список (язык, код) для всех fenced-блоков Markdown."""
    return re.findall(r"```([^\n`]*)\n([\s\S]*?)```", markdown_text or "")


def strip_outer_code_fence(text):
    """Снимает единственную внешнюю Markdown-обёртку, если модель вернула только её."""
    stripped = (text or "").strip()
    match = re.fullmatch(r"```[^\n]*\n(.*?)\n```", stripped, flags=re.S)
    return match.group(1) if match else stripped


def unified_diff_text(original, proposed):
    return "".join(difflib.unified_diff(
        original.splitlines(True), proposed.splitlines(True),
        fromfile="Исходный файл", tofile="Предложенная версия"
    ))
