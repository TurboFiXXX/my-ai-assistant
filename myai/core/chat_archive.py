"""Validated, portable JSON archives for individual conversations."""

import json
from datetime import datetime


ARCHIVE_FORMAT = "my-ai-assistant-chat"
ARCHIVE_VERSION = 1
MAX_ARCHIVE_BYTES = 2 * 1024 * 1024
MAX_MESSAGES = 5000
MAX_TITLE_CHARS = 200
MAX_MESSAGE_CHARS = 200_000
ALLOWED_ROLES = {"user", "assistant"}


def export_conversation_archive(title, messages, exported_at=None):
    """Serialize a conversation without system prompts or database identifiers."""
    clean_title = " ".join(str(title or "Разговор").split()).strip()[:MAX_TITLE_CHARS]
    clean_messages = []
    for role, content in messages:
        role = str(role or "").casefold()
        content = str(content or "").strip()
        if role in ALLOWED_ROLES and content:
            clean_messages.append({"role": role, "content": content})
    if not clean_messages:
        raise ValueError("В разговоре нет сообщений для экспорта.")
    if len(clean_messages) > MAX_MESSAGES:
        raise ValueError("В разговоре слишком много сообщений для одного архива.")
    payload = {
        "format": ARCHIVE_FORMAT,
        "version": ARCHIVE_VERSION,
        "exported_at": exported_at or datetime.now().astimezone().isoformat(timespec="seconds"),
        "title": clean_title or "Разговор",
        "messages": clean_messages,
    }
    raw = json.dumps(payload, ensure_ascii=False, indent=2)
    if len(raw.encode("utf-8")) > MAX_ARCHIVE_BYTES:
        raise ValueError("Архив превышает допустимый размер 2 МиБ.")
    return raw + "\n"


def parse_conversation_archive(raw):
    """Validate an archive and return (title, safe user/assistant messages)."""
    if isinstance(raw, bytes):
        if len(raw) > MAX_ARCHIVE_BYTES:
            raise ValueError("Архив слишком большой (максимум 2 МиБ).")
        try:
            raw = raw.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValueError("Архив должен быть в формате UTF-8.") from exc
    elif not isinstance(raw, str):
        raise ValueError("Неверный формат архива.")
    if len(raw.encode("utf-8")) > MAX_ARCHIVE_BYTES:
        raise ValueError("Архив слишком большой (максимум 2 МиБ).")
    try:
        payload = json.loads(raw)
    except (json.JSONDecodeError, UnicodeError) as exc:
        raise ValueError("Файл не является корректным JSON-архивом.") from exc
    if not isinstance(payload, dict) or payload.get("format") != ARCHIVE_FORMAT:
        raise ValueError("Это не архив чата My AI Assistant.")
    if payload.get("version") != ARCHIVE_VERSION:
        raise ValueError("Версия архива не поддерживается.")
    title = payload.get("title")
    rows = payload.get("messages")
    if not isinstance(title, str) or not title.strip() or len(title) > MAX_TITLE_CHARS:
        raise ValueError("Название разговора отсутствует или слишком длинное.")
    if not isinstance(rows, list) or not rows or len(rows) > MAX_MESSAGES:
        raise ValueError("Архив должен содержать от 1 до 5000 сообщений.")
    messages = []
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError("Обнаружена некорректная запись сообщения.")
        role = row.get("role")
        content = row.get("content")
        if not isinstance(role, str) or role not in ALLOWED_ROLES:
            raise ValueError("Архив может содержать только сообщения пользователя и ассистента.")
        if not isinstance(content, str) or not content.strip() or len(content) > MAX_MESSAGE_CHARS:
            raise ValueError("Обнаружено пустое или слишком длинное сообщение.")
        messages.append((role, content))
    return " ".join(title.split()).strip(), messages
