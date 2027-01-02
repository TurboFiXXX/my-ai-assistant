"""Настройки интеграций: токен Home Assistant хранится зашифрованным (Windows DPAPI)."""

import base64
import json
import os
import tempfile
from pathlib import Path

from . import secrets_store

PLAIN_KEY = "ha_token"
SECRET_KEY = "ha_token_dpapi"


def _read_raw(path):
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _write_raw(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".integrations.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            json.dump(data, handle, ensure_ascii=False, indent=2)
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def _encrypt(token):
    blob = secrets_store._dpapi_transform(token.encode("utf-8"), True)
    return base64.b64encode(blob).decode("ascii")


def _decrypt(value):
    try:
        blob = base64.b64decode(value, validate=True)
        return secrets_store._dpapi_transform(blob, False).decode("utf-8")
    except (OSError, ValueError, RuntimeError):
        # Другой профиль Windows или повреждённые данные: токен нужно ввести заново.
        return ""


def load(path):
    """Возвращает url, token и allowed_entities; старый открытый токен шифрует."""
    data = _read_raw(path)
    token = str(data.get(PLAIN_KEY) or "")
    if token:
        try:
            migrated = {k: v for k, v in data.items() if k != PLAIN_KEY}
            migrated[SECRET_KEY] = _encrypt(token)
            _write_raw(path, migrated)
        except (OSError, RuntimeError):
            pass  # не удалось зашифровать: оставляем файл как есть, токен не теряем
    elif data.get(SECRET_KEY):
        token = _decrypt(str(data[SECRET_KEY]))
    return {
        "url": str(data.get("ha_url") or ""),
        "token": token,
        "allowed_entities": data.get("allowed_entities") or [],
    }


def save(path, data):
    """Сохраняет настройки; открытый токен на диск не попадает."""
    clean = {k: v for k, v in data.items() if k not in (PLAIN_KEY, SECRET_KEY)}
    token = str(data.get(PLAIN_KEY) or "")
    if token:
        clean[SECRET_KEY] = _encrypt(token)
    else:
        # Пустой токен не стирает уже сохранённый (например, если он не расшифровался).
        old = _read_raw(path)
        if old.get(SECRET_KEY):
            clean[SECRET_KEY] = old[SECRET_KEY]
    _write_raw(path, clean)
