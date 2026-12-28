"""Локальные напоминания с контролем пользователя (без фонового демона).

Напоминания хранятся в reminders.json рядом с остальными пользовательскими
данными. Бэкенд не выполняет действий самостоятельно: приложение само
опрашивает наступление срока и показывает/озвучивает уведомление.
"""

import json
import os
import secrets
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from ..config import DATA_DIR

REMINDERS_PATH = DATA_DIR / "reminders.json"
MAX_REMINDERS = 100
MAX_TEXT_CHARS = 500
MIN_LEAD_SECONDS = 10


def _write_atomically(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=str(path.parent),
            prefix=f".{path.name}.", suffix=".tmp", delete=False,
        ) as handle:
            temporary = Path(handle.name)
            json.dump(data, handle, ensure_ascii=False, indent=2)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temporary, path)
        temporary = None
    finally:
        if temporary is not None:
            try:
                temporary.unlink(missing_ok=True)
            except OSError:
                pass


def load_reminders(path=None):
    target = Path(path or REMINDERS_PATH)
    try:
        if target.is_file():
            data = json.loads(target.read_text(encoding="utf-8"))
            if isinstance(data, list):
                return [item for item in data if isinstance(item, dict) and item.get("id") and item.get("text")]
    except (OSError, ValueError):
        pass
    return []


def save_reminders(rows, path=None):
    target = Path(path or REMINDERS_PATH)
    clean = []
    for row in rows[:MAX_REMINDERS]:
        text = " ".join(str(row.get("text") or "").split()).strip()[:MAX_TEXT_CHARS]
        if not text:
            continue
        clean.append({
            "id": str(row.get("id") or secrets.token_urlsafe(8)),
            "text": text,
            "due_at": str(row.get("due_at") or ""),
            "done": bool(row.get("done")),
            "notified": bool(row.get("notified")),
            "created_at": str(row.get("created_at") or datetime.now().isoformat(timespec="seconds")),
        })
    _write_atomically(target, clean)
    return clean


def create_reminder(text, due_at=None, *, snooze_minutes=None, path=None, now=None):
    """Создаёт напоминание; `due_at` — ISO-строка или None (через 5 минут)."""
    clean_text = " ".join(str(text or "").split()).strip()
    if not clean_text:
        raise ValueError("Текст напоминания не может быть пустым")
    if len(clean_text) > MAX_TEXT_CHARS:
        raise ValueError(f"Текст напоминания длинее {MAX_TEXT_CHARS} символов")
    current = now or datetime.now()
    if due_at:
        try:
            due = datetime.fromisoformat(str(due_at).strip())
        except ValueError as exc:
            raise ValueError("Укажите дату и время в формате ГГГГ-ММ-ДДТЧЧ:ММ") from exc
    elif snooze_minutes is not None:
        minutes = int(snooze_minutes)
        if not 1 <= minutes <= 60 * 24 * 30:
            raise ValueError("Интервал отложки должен быть от 1 минуты до 30 дней")
        due = current + timedelta(minutes=minutes)
    else:
        due = current + timedelta(minutes=5)
    rows = load_reminders(path)
    if len([r for r in rows if not r.get("done")]) >= MAX_REMINDERS:
        raise ValueError("Достигнут лимит активных напоминаний (100)")
    entry = {
        "id": secrets.token_urlsafe(8),
        "text": clean_text,
        "due_at": due.isoformat(timespec="seconds"),
        "done": False,
        "notified": False,
        "created_at": current.isoformat(timespec="seconds"),
    }
    rows.append(entry)
    save_reminders(rows, path)
    return entry


def due_reminders(*, path=None, now=None, mark_notified=False):
    """Возвращает активные напоминания, срок которых уже наступил."""
    current = now or datetime.now()
    rows = load_reminders(path)
    due = []
    for row in rows:
        if row.get("done") or row.get("notified"):
            continue
        try:
            due_at = datetime.fromisoformat(str(row.get("due_at") or ""))
        except ValueError:
            continue
        if due_at <= current:
            due.append(row)
    if due and mark_notified:
        ids = {row["id"] for row in due}
        for row in rows:
            if row["id"] in ids:
                row["notified"] = True
        save_reminders(rows, path)
    return due


def mark_done(reminder_id, *, done=True, path=None):
    rows = load_reminders(path)
    found = False
    for row in rows:
        if row["id"] == str(reminder_id):
            row["done"] = bool(done)
            if done:
                row["notified"] = True
            found = True
            break
    if not found:
        raise ValueError("Напоминание не найдено")
    return save_reminders(rows, path)


def delete_reminder(reminder_id, *, path=None):
    rows = load_reminders(path)
    remaining = [row for row in rows if row["id"] != str(reminder_id)]
    if len(remaining) == len(rows):
        raise ValueError("Напоминание не найдено")
    return save_reminders(remaining, path)
