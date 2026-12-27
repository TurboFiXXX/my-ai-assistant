"""Разбор явных команд чата для чтения/подготовки/изменения текстовых файлов."""

import re
from pathlib import Path

from .documents import TEXT_EXTENSIONS, read_text_file

_FILENAME_RE = re.compile(
    r"""(?<![\w.-])([^\s"'<>|]+\.(?:txt|md|py|json|yaml|yml|csv|log|ini|xml|html|css|js))""",
    re.IGNORECASE,
)


def parse_chat_file_command(prompt, user_files_dir):
    """Возвращает структурированное действие или None, если это обычное сообщение.

    Возможные действия: read, create, edit, error.
    """
    text = (prompt or "").strip()
    lower = text.casefold()

    if lower.startswith(("прочитай файл:", "прочитать файл:", "покажи файл:")):
        raw_path = text.split(":", 1)[1].strip().strip('"')
        target = Path(raw_path).expanduser()
        if not target.is_absolute():
            candidate = Path(user_files_dir) / target
            if candidate.is_file():
                target = candidate
        target = target.resolve()
        if target.suffix.casefold() not in TEXT_EXTENSIONS or not target.is_file():
            return {
                "action": "error",
                "title": "Файл недоступен",
                "message": "Укажи существующий текстовый файл поддерживаемого формата.",
            }
        try:
            content = read_text_file(target)
        except Exception as exc:
            return {"action": "error", "title": "Ошибка чтения", "message": str(exc)}
        return {"action": "read", "path": target, "content": content, "text": text}

    if lower.startswith(("создай файл:", "создать файл:")):
        instruction = text.split(":", 1)[1].strip()
        if not instruction:
            return {
                "action": "error",
                "title": "Создание файла",
                "message": "После двоеточия опиши, какой файл нужно подготовить.",
            }
        requested_path = None
        match = _FILENAME_RE.search(instruction)
        if match:
            candidate = Path(match.group(1)).expanduser()
            requested_path = candidate if candidate.is_absolute() else Path(user_files_dir) / candidate
        return {"action": "create", "path": requested_path}

    if lower.startswith(("измени файл:", "изменить файл:", "редактируй файл:")):
        payload = text.split(":", 1)[1].strip()
        if "|" not in payload:
            return {
                "action": "error",
                "title": "Изменение файла",
                "message": "Используй формат: измени файл: полный_путь | что именно изменить",
            }
        raw_path, instruction = payload.split("|", 1)
        target = Path(raw_path.strip().strip('"')).expanduser()
        if not target.is_absolute():
            candidate = Path(user_files_dir) / target
            if candidate.is_file():
                target = candidate
        if target.suffix.casefold() not in TEXT_EXTENSIONS or not target.is_file():
            return {
                "action": "error",
                "title": "Файл недоступен",
                "message": "Укажи существующий текстовый файл поддерживаемого формата.",
            }
        try:
            original = read_text_file(target)
        except Exception as exc:
            return {"action": "error", "title": "Ошибка чтения", "message": str(exc)}
        return {
            "action": "edit",
            "path": target,
            "original": original,
            "instruction": instruction.strip(),
        }

    return None
