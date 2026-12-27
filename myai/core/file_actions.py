"""Безопасные действия с файлами по запросу из чата (двухшаговое подтверждение).

Использует проверенные функции myai.core.documents:
- чтение с ограничениями;
- создание без перезаписи;
- обновление через .bak, который никогда не перезаписывается.

Путь инициирует пользователь, модель готовит содержимое, запись выполняется
только после явного подтверждения одноразовым токеном.
"""

import secrets
import threading
import time
from pathlib import Path

from ..config import DATA_DIR, USER_FILES_DIR
from .documents import (
    TEXT_EXTENSIONS,
    encode_utf8_limited,
    read_text_file,
    update_text_file_with_backup,
    write_new_text_file,
)
from .file_commands import parse_chat_file_command

_pending = {}
_lock = threading.Lock()
AUDIT_PATH = DATA_DIR / "file_actions_audit.jsonl"


def _audit(event, **fields):
    import json
    try:
        AUDIT_PATH.parent.mkdir(parents=True, exist_ok=True)
        with AUDIT_PATH.open("a", encoding="utf-8") as f:
            f.write(json.dumps({"at": time.strftime("%Y-%m-%dT%H:%M:%S"), "event": event, **fields}, ensure_ascii=False) + "\n")
    except OSError:
        pass


def _safe_target(path):
    """Разрешает только файлы внутри USER_FILES_DIR с поддерживаемым расширением."""
    if path is None:
        return None
    root = user_files_dir().resolve()
    target = Path(path).expanduser()
    if not target.is_absolute():
        target = root / target
    target = target.resolve()
    if root not in target.parents:
        return None
    if target.suffix.casefold() not in TEXT_EXTENSIONS:
        return None
    return target


def user_files_dir():
    """Текущая папка пользовательских файлов (учитывает подмену в тестах)."""
    return USER_FILES_DIR


def parse_command(prompt, directory=None):
    """Разбирает явные команды чата; возвращает None для обычных сообщений."""
    return parse_chat_file_command(prompt, directory or user_files_dir())


def prepare_create(name, content):
    """Готовит создание нового файла в USER_FILES_DIR; возвращает предложение с токеном."""
    target = _safe_target(name)
    if target is None:
        raise ValueError("Можно создавать только текстовые файлы внутри папки пользовательских файлов")
    if target.exists():
        raise FileExistsError(f"{target.name} уже существует. Перезапись запрещена.")
    encode_utf8_limited(content)
    return _store("create", target, content, f"Создать файл {target.name}")


def prepare_edit(name, content):
    """Готовит изменение существующего файла; возвращает предложение с токеном."""
    target = _safe_target(name)
    if target is None or not target.is_file():
        raise ValueError("Файл не найден или не входит в папку пользовательских файлов")
    original = read_text_file(target)
    encode_utf8_limited(content)
    return _store("edit", target, content, f"Изменить файл {target.name} (создаст .bak)", original=original)


def _store(kind, target, content, summary, original=""):
    token = secrets.token_urlsafe(16)
    with _lock:
        _pending[token] = {
            "kind": kind, "path": str(target), "content": content,
            "original": original, "at": time.time(),
        }
    _audit("file_action_proposed", kind=kind, path=target.name)
    return {
        "approve_token": token,
        "kind": kind,
        "name": target.name,
        "path": str(target),
        "summary": summary,
        "content": content,
        "original": original,
        "expires_in": 180,
    }


def confirm(approve_token, confirmed=False):
    """Выполняет предложение только после явного подтверждения."""
    if not confirmed:
        raise ValueError("Требуется явное подтверждение пользователя")
    with _lock:
        proposal = _pending.pop(str(approve_token or ""), None)
    if not proposal:
        raise ValueError("Предложение не найдено или уже использовано")
    if time.time() - proposal["at"] > 180:
        raise ValueError("Срок подтверждения истёк (180 секунд)")
    target = _safe_target(proposal["path"])
    if target is None:
        raise ValueError("Путь больше не допустим")
    try:
        if proposal["kind"] == "create":
            write_new_text_file(target, proposal["content"])
            backup = None
        else:
            backup = update_text_file_with_backup(target, proposal["content"])
    except Exception as exc:
        _audit("file_action_failed", kind=proposal["kind"], path=target.name, error=str(exc))
        raise
    _audit("file_action_executed", kind=proposal["kind"], path=target.name, backup=backup.name if backup else None)
    return {
        "ok": True, "kind": proposal["kind"], "name": target.name,
        "path": str(target), "backup": backup.name if backup else None,
    }
