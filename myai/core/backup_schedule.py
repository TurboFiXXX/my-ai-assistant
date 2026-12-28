"""Автоматические резервные копии и ротация архивов пользовательских данных.

Политика по умолчанию: ежедневно при запуске приложения, если с последнего
бэкапа прошло больше 24 часов; хранится не более 14 архивов. Восстановление
всегда выполняется через backup.restore_data_backup с предварительной
страховочной копией текущего состояния.
"""

import json
import os
import tempfile
from datetime import datetime, timedelta
from pathlib import Path

from ..config import DATA_DIR, _write_json_atomically
from . import backup

SETTINGS_PATH = DATA_DIR / "backup_settings.json"
DEFAULT_SETTINGS = {
    "auto_enabled": True,
    "interval_hours": 24,
    "keep_count": 14,
}
MIN_INTERVAL_HOURS = 1
MAX_INTERVAL_HOURS = 24 * 30
MIN_KEEP = 1
MAX_KEEP = 50


def load_backup_settings():
    result = dict(DEFAULT_SETTINGS)
    try:
        if SETTINGS_PATH.is_file():
            data = json.loads(SETTINGS_PATH.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                result["auto_enabled"] = bool(data.get("auto_enabled", True))
                result["interval_hours"] = max(
                    MIN_INTERVAL_HOURS,
                    min(MAX_INTERVAL_HOURS, int(data.get("interval_hours", 24))),
                )
                result["keep_count"] = max(MIN_KEEP, min(MAX_KEEP, int(data.get("keep_count", 14))))
    except (OSError, ValueError, TypeError):
        pass
    return result


def save_backup_settings(settings):
    current = load_backup_settings()
    current["auto_enabled"] = bool(settings.get("auto_enabled", current["auto_enabled"]))
    current["interval_hours"] = max(
        MIN_INTERVAL_HOURS,
        min(MAX_INTERVAL_HOURS, int(settings.get("interval_hours", current["interval_hours"]))),
    )
    current["keep_count"] = max(
        MIN_KEEP, min(MAX_KEEP, int(settings.get("keep_count", current["keep_count"])))
    )
    _write_json_atomically(SETTINGS_PATH, current)
    return current


def list_backups():
    """Возвращает список архивов от новых к старым с размером и датой."""
    backup_dir = DATA_DIR / "Backups"
    entries = []
    try:
        for path in sorted(backup_dir.glob("MyAI_backup_*.zip"), key=lambda p: p.stat().st_mtime, reverse=True):
            stat = path.stat()
            entries.append({
                "name": path.name,
                "size_kb": round(stat.st_size / 1024, 1),
                "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(timespec="seconds"),
            })
    except OSError:
        pass
    return entries


def rotate_backups(keep_count=None):
    """Удаляет самые старые архивы сверх лимита; возвращает число удалённых."""
    if keep_count is None:
        keep_count = load_backup_settings()["keep_count"]
    entries = list_backups()
    removed = 0
    for item in entries[int(keep_count):]:
        try:
            (DATA_DIR / "Backups" / item["name"]).unlink(missing_ok=True)
            removed += 1
        except OSError:
            continue
    return removed


def maybe_auto_backup(now=None):
    """Создаёт архив при запуске, если прошло достаточно времени."""
    settings = load_backup_settings()
    if not settings["auto_enabled"]:
        return {"created": False, "reason": "disabled"}
    entries = list_backups()
    if entries:
        try:
            last = datetime.fromisoformat(entries[0]["modified"])
            current = now or datetime.now()
            if (current - last) < timedelta(hours=settings["interval_hours"]):
                return {"created": False, "reason": "recent"}
        except ValueError:
            pass
    path = backup.create_data_backup()
    rotate_backups()
    return {"created": True, "name": path.name, "size_kb": round(path.stat().st_size / 1024, 1)}


def delete_backup(name):
    """Удаляет один архив по имени (только внутри Backups)."""
    clean = Path(str(name or "")).name
    if not clean.startswith("MyAI_backup_") or not clean.endswith(".zip"):
        raise ValueError("Недопустимое имя архива")
    target = (DATA_DIR / "Backups" / clean).resolve()
    if target.parent != (DATA_DIR / "Backups").resolve() or not target.is_file():
        raise ValueError("Архив не найден")
    target.unlink()
    return list_backups()


def restore_with_safety(name):
    """Делает страховочный архив перед восстановлением и вызывает безопасный restore."""
    clean = Path(str(name or "")).name
    if not clean.startswith("MyAI_backup_") or not clean.endswith(".zip"):
        raise ValueError("Недопустимое имя архива")
    target = (DATA_DIR / "Backups" / clean).resolve()
    if target.parent != (DATA_DIR / "Backups").resolve() or not target.is_file():
        raise ValueError("Архив не найден")
    safety = backup.create_data_backup()
    backup.restore_data_backup(target)
    return {"ok": True, "restored": clean, "safety_backup": safety.name}
