"""Безопасный запуск разрешённых программ с явным подтверждением пользователя.

Принципы (в духе file_actions.py и homeassistant.py):
- никаких shell-команд, PowerShell, CMD, скриптов и произвольных аргументов;
- запускаются только программы из whitelist пользователя и несколько
  встроенных безопасных действий (открыть папку Files, открыть https URL,
  открыть Диспетчер задач);
- инициатором может быть чат, но выполнение — только после явного
  подтверждения в окне проверки с одноразовым токеном (120 секунд);
- каждый proposes/confirm/deny пишется в локальный журнал аудита без секретов.
"""

import json
import os
import re
import secrets
import shutil
import subprocess
import threading
import time
import urllib.parse
from datetime import datetime
from pathlib import Path

from ..config import DATA_DIR, USER_FILES_DIR

AUDIT_PATH = DATA_DIR / "system_actions_audit.jsonl"
WHITELIST_PATH = DATA_DIR / "allowed_programs.json"
PENDING_TTL = 120
MAX_WHITELIST = 30
MAX_NAME_CHARS = 120

FORBIDDEN_EXTENSIONS = {".ps1", ".bat", ".cmd", ".vbs", ".vbe", ".js", ".jse", ".wsf", ".wsh", ".hta", ".scr", ".msi", ".reg"}
BUILTIN_ACTIONS = {
    "open_files": "Открыть папку пользовательских файлов в Проводнике",
    "open_taskmgr": "Открыть Диспетчер задач Windows",
}
_pending = {}
_lock = threading.Lock()


def audit(event, **fields):
    """Пишет строку JSON в локальный журнал аудита (без токенов и секретов)."""
    try:
        AUDIT_PATH.parent.mkdir(parents=True, exist_ok=True)
        row = {"at": datetime.now().astimezone().isoformat(timespec="seconds"), "event": event, **fields}
        with AUDIT_PATH.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    except OSError:
        pass


def load_whitelist():
    """Возвращает список разрешённых пользователем программ (имя →绝对路径)."""
    try:
        if WHITELIST_PATH.is_file():
            data = json.loads(WHITELIST_PATH.read_text(encoding="utf-8"))
            if isinstance(data, list):
                clean = {}
                for item in data[:MAX_WHITELIST]:
                    if isinstance(item, dict):
                        name = " ".join(str(item.get("name") or "").split()).strip()[:MAX_NAME_CHARS]
                        path = str(item.get("path") or "").strip()
                        if name and path:
                            clean[name.casefold()] = path
                return clean
    except (OSError, ValueError):
        pass
    return {}


def save_whitelist(entries):
    """Атомарно сохраняет whitelist программ; возвращает нормализованный список."""
    clean = []
    seen = set()
    for item in entries or []:
        if not isinstance(item, dict):
            continue
        name = " ".join(str(item.get("name") or "").split()).strip()[:MAX_NAME_CHARS]
        path = str(item.get("path") or "").strip()
        if not name or not path or name.casefold() in seen:
            continue
        validated = _validate_program(path)
        if validated is None:
            raise ValueError(f"Программа «{name}» недоступна или не входит в список разрешённых типов: {path}")
        seen.add(name.casefold())
        clean.append({"name": name, "path": validated})
        if len(clean) >= MAX_WHITELIST:
            break
    from ..config import _write_json_atomically
    _write_json_atomically(WHITELIST_PATH, clean)
    audit("whitelist_updated", count=len(clean))
    return clean


def _validate_program(path):
    """Проверяет, что путь указывает на существующий исполняемый файл безопасного типа."""
    raw = str(path or "").strip().strip('"')
    if not raw or len(raw) > 400:
        return None
    if any(ch in raw for ch in ("\n", "\r", "\0", "|", "&", "<", ">", ";", "`", "$")):
        return None
    candidate = Path(raw).expanduser()
    if not candidate.is_absolute():
        found = shutil.which(raw)
        if not found:
            return None
        candidate = Path(found)
    try:
        resolved = candidate.resolve(strict=True)
    except OSError:
        return None
    if not resolved.is_file():
        return None
    if resolved.suffix.casefold() in FORBIDDEN_EXTENSIONS:
        return None
    if os.name == "nt" and resolved.suffix.casefold() not in {".exe", ".com"}:
        return None
    return str(resolved)


def _safe_url(value):
    parsed = urllib.parse.urlsplit(str(value or "").strip())
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        return None
    if parsed.username or parsed.password:
        return None
    url = parsed.geturl()
    return url if len(url) <= 2000 else None


def propose(command, *, program_name="", owner_hwnd=0):
    """Готовит действие и возвращает предложение с одноразовым токеном.

    `command` — строка из чата или идентификатор встроенного действия.
    Выполнение не производится до вызова confirm().
    """
    raw = " ".join(str(command or "").split()).strip()
    if not raw:
        raise ValueError("Пустая команда")
    if len(raw) > 300:
        raise ValueError("Команда слишком длинная")

    kind = ""
    target = ""
    summary = ""
    argv = []
    lower = raw.casefold()

    if raw in BUILTIN_ACTIONS:
        kind = raw
        summary = BUILTIN_ACTIONS[raw]
        target = str(USER_FILES_DIR) if kind == "open_files" else "taskmgr.exe"
    elif lower.startswith("открой сайт ") or lower.startswith("открой ссылку "):
        prefix = "открой сайт " if lower.startswith("открой сайт ") else "открой ссылку "
        url = _safe_url(raw[len(prefix):].strip())
        if not url:
            raise ValueError("Разрешены только ссылки http:// или https:// без логина и пароля")
        kind = "open_url"
        target = url
        summary = "Открыть ссылку в системном браузере"
    else:
        match = re.match(r"(?i)^(?:открой|запусти|open|launch|start)\s+(?:программу|приложение|program|app)?\s*(.+)$", raw)
        candidate_name = " ".join((match.group(1) if match else raw).split()).strip().strip('"')
        if not candidate_name or len(candidate_name) > MAX_NAME_CHARS:
            raise ValueError("Не удалось распознать название программы")
        allowed = load_whitelist()
        path = allowed.get(candidate_name.casefold())
        if path is None:
            # Прямой путь допустим только если он уже добавлен в whitelist.
            for stored_path in allowed.values():
                if stored_path.casefold() == candidate_name.casefold():
                    path = stored_path
                    break
        if path is None:
            raise ValueError(
                "Программа не разрешена. Добавь её в whitelist на экране «Безопасные действия». "
                "Запуск произвольных команд, PowerShell и CMD запрещён."
            )
        validated = _validate_program(path)
        if validated is None:
            raise ValueError("Разрешённая программа больше не доступна или не прошла проверку")
        kind = "launch"
        target = validated
        summary = f"Запустить разрешённую программу «{candidate_name}»"

    token = secrets.token_urlsafe(16)
    with _lock:
        _pending[token] = {
            "kind": kind, "target": target, "summary": summary,
            "argv": argv, "at": time.time(), "owner_hwnd": int(owner_hwnd or 0),
        }
    audit("system_action_proposed", kind=kind, target=_display_target(kind, target), program=program_name)
    return {
        "approve_token": token,
        "kind": kind,
        "summary": summary,
        "target": _display_target(kind, target),
        "expires_in": PENDING_TTL,
    }


def open_folder_on_top(folder, owner_hwnd=0):
    """Открывает папку в Проводнике поверх окна приложения."""
    import ctypes
    from ctypes import wintypes

    target = Path(folder)
    target.mkdir(parents=True, exist_ok=True)
    if os.name != "nt":
        raise RuntimeError("Доступно только в Windows")
    os.startfile(str(target))
    try:
        user32 = ctypes.windll.user32
        EnumWindowsProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        found = []

        def enum_cb(hwnd, _lparam):
            if not user32.IsWindowVisible(hwnd):
                return True
            cls = ctypes.create_unicode_buffer(256)
            user32.GetClassNameW(hwnd, cls, 256)
            if cls.value == "CabinetWClass":
                found.append(hwnd)
            return True

        for _ in range(20):
            found.clear()
            user32.EnumWindows(EnumWindowsProc(enum_cb), 0)
            if found:
                hwnd = found[0]
                user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                user32.SetWindowPos(hwnd, -1, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0040)
                user32.SetWindowPos(hwnd, -2, 0, 0, 0, 0, 0x0001 | 0x0002 | 0x0040)
                try:
                    user32.SetForegroundWindow(hwnd)
                except Exception:
                    pass
                break
            time.sleep(0.1)
    except Exception:
        pass
    return True


def _display_target(kind, target):
    if kind == "open_url":
        return str(urllib.parse.urlsplit(target).hostname or "")
    return Path(target).name if kind != "open_files" else "Files"


def confirm(approve_token, confirmed=False):
    """Выполняет действие только после явного подтверждения одноразовым токеном."""
    if not confirmed:
        audit("system_action_denied")
        raise ValueError("Требуется явное подтверждение пользователя")
    with _lock:
        proposal = _pending.pop(str(approve_token or ""), None)
    if not proposal:
        raise ValueError("Предложение не найдено или уже использовано")
    if time.time() - proposal["at"] > PENDING_TTL:
        raise ValueError("Срок подтверждения истёк (120 секунд)")

    kind = proposal["kind"]
    target = proposal["target"]
    try:
        if kind == "open_url":
            url = _safe_url(target)
            if not url:
                raise ValueError("Недопустимый URL")
            import webbrowser
            webbrowser.open(url)
        elif kind == "open_files":
            if os.name != "nt":
                raise RuntimeError("Действие доступно только в Windows")
            open_folder_on_top(USER_FILES_DIR, proposal.get("owner_hwnd", 0))
        elif kind == "open_taskmgr":
            if os.name != "nt":
                raise RuntimeError("Действие доступно только в Windows")
            subprocess.Popen(["taskmgr.exe"], shell=False)
        elif kind == "launch":
            validated = _validate_program(target)
            if validated is None:
                raise ValueError("Программа больше не прошла проверку безопасности")
            allowed = load_whitelist()
            if validated not in allowed.values():
                raise ValueError("Программа удалена из whitelist до подтверждения")
            subprocess.Popen([validated], shell=False, cwd=str(USER_FILES_DIR))
        else:
            raise ValueError("Неизвестный тип действия")
    except Exception as exc:
        audit("system_action_failed", kind=kind, target=_display_target(kind, target), error=str(exc))
        raise
    audit("system_action_executed", kind=kind, target=_display_target(kind, target))
    return {"ok": True, "kind": kind, "summary": proposal["summary"]}


def recent_audit(limit=30):
    """Возвращает последние записи журнала аудита для экрана «Безопасные действия»."""
    try:
        if not AUDIT_PATH.is_file():
            return []
        lines = AUDIT_PATH.read_text(encoding="utf-8").splitlines()[-int(limit):]
        result = []
        for line in lines:
            try:
                item = json.loads(line)
                if isinstance(item, dict):
                    result.append(item)
            except ValueError:
                continue
        return list(reversed(result))
    except OSError:
        return []
