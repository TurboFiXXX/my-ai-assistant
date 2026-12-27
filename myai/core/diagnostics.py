"""Безопасные проверки состояния My AI Assistant без изменения пользовательских данных."""

import json
import os
import shutil
import sqlite3
import sys
import urllib.error
import urllib.request
from datetime import datetime
from importlib.util import find_spec
from pathlib import Path


def _result(name, status, description, recommendation=""):
    return {
        "name": name,
        "status": status,
        "description": description,
        "recommendation": recommendation,
    }


def _fetch_ollama_tags(url, timeout):
    request = urllib.request.Request(
        url.rstrip("/") + "/api/tags",
        headers={"Accept": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        if response.status != 200:
            raise RuntimeError(f"HTTP {response.status}")
        payload = json.loads(response.read().decode("utf-8"))
    models = payload.get("models", []) if isinstance(payload, dict) else []
    return {
        str(item["name"])
        for item in models
        if isinstance(item, dict) and item.get("name")
    }


def check_ollama(url, timeout=3):
    """Проверяет реальный HTTP API Ollama."""
    try:
        _fetch_ollama_tags(url, timeout)
        return _result("Ollama", "OK", f"HTTP API доступен: {url.rstrip('/')}/api/tags")
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, RuntimeError) as exc:
        return _result(
            "Ollama", "ERROR", f"Не удалось получить ответ от Ollama: {exc}",
            "Запустите Ollama и проверьте адрес сервера и порт 11434.",
        )


def check_model(selected_model, available_models):
    """Сверяет выбор интерфейса со списком моделей, полученным от Ollama."""
    selected_model = str(selected_model or "").strip()
    if not selected_model:
        return _result(
            "Выбранная модель", "WARNING", "В интерфейсе модель не выбрана.",
            "Выберите установленную модель в списке моделей.",
        )
    if available_models is None:
        return _result(
            "Выбранная модель", "WARNING",
            "Список моделей недоступен, поскольку Ollama не ответила.",
            "Сначала восстановите доступность Ollama.",
        )
    if selected_model in available_models:
        return _result(
            "Выбранная модель", "OK",
            f"Выбранная модель «{selected_model}» присутствует в Ollama.",
        )
    return _result(
        "Выбранная модель", "ERROR",
        f"Выбранная модель «{selected_model}» не найдена в списке Ollama.",
        "Обновите список моделей или выберите установленную модель.",
    )


def check_sqlite(db_path):
    """Проверяет реальную базу SQLite строго в режиме только чтения."""
    path = Path(db_path)
    if not path.is_file():
        return _result(
            "База SQLite", "ERROR", f"Файл базы не найден: {path}",
            "Проверьте путь к пользовательской базе данных.",
        )

    connection = None
    try:
        uri = path.resolve().as_uri() + "?mode=ro"
        connection = sqlite3.connect(uri, uri=True, timeout=2)
        connection.execute("PRAGMA query_only=ON")
        check = connection.execute("PRAGMA quick_check").fetchone()
        if not check or str(check[0]).lower() != "ok":
            detail = str(check[0]) if check else "пустой результат"
            return _result(
                "База SQLite", "ERROR", f"Проверка целостности не пройдена: {detail}",
                "Не изменяйте базу вручную. Сначала проверьте резервные копии.",
            )

        tables = {
            row[0] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        required = {"conversations", "messages", "long_term_memory"}
        missing = sorted(required - tables)
        if missing:
            return _result(
                "База SQLite", "WARNING",
                "База читается, но отсутствуют таблицы: " + ", ".join(missing),
                "Проверьте совместимость схемы базы с версией приложения.",
            )
        return _result(
            "База SQLite", "OK",
            "База открыта только для чтения; SQLite quick_check пройден.",
        )
    except (sqlite3.Error, OSError, ValueError) as exc:
        return _result(
            "База SQLite", "ERROR", f"Не удалось проверить базу: {exc}",
            "Проверьте доступность файла и состояние базы данных.",
        )
    finally:
        if connection is not None:
            connection.close()


def check_appdata(appdata_dir, data_dir):
    """Проверяет APPDATA и пользовательский каталог без пробной записи файлов."""
    appdata = Path(appdata_dir)
    data = Path(data_dir)
    if not appdata.is_dir():
        return _result(
            "Папка APPDATA", "ERROR", f"Каталог APPDATA не найден: {appdata}",
            "Проверьте переменную окружения APPDATA и профиль Windows.",
        )
    if not os.access(appdata, os.R_OK | os.W_OK):
        return _result(
            "Папка APPDATA", "WARNING",
            f"Каталог APPDATA существует, но права доступа ограничены: {appdata}",
            "Проверьте права пользователя Windows на этот каталог.",
        )
    if not data.is_dir():
        return _result(
            "Папка данных", "WARNING",
            f"Пользовательский каталог не найден: {data}",
            "Проверьте расположение данных My AI Assistant.",
        )
    if not os.access(data, os.R_OK | os.W_OK):
        return _result(
            "Папка данных", "WARNING",
            f"Нет подтверждённого доступа чтения/записи к {data}",
            "Проверьте разрешения каталога MyAIAssistant.",
        )
    return _result(
        "Папка APPDATA", "OK",
        f"APPDATA и пользовательский каталог доступны: {data}",
    )


def check_components(app_dir):
    """Проверяет импортируемость ключевых модулей в исходной и PyInstaller-сборке."""
    required_modules = (
        "myai.config",
        "myai.core.database",
        "myai.core.ollama",
        "myai.bridge.server",
    )
    # В автономной сборке моста PySide6 не нужен; в полной сборке проверяем и GUI.
    if not getattr(sys, "frozen", False) or find_spec("PySide6") is not None:
        required_modules += (
            "PySide6",
            "myai.ui.main_window",
            "myai.workers.ollama_workers",
        )
    missing = []
    for module_name in required_modules:
        try:
            if find_spec(module_name) is None:
                missing.append(module_name)
        except (ImportError, ModuleNotFoundError, ValueError):
            missing.append(module_name)

    root = Path(app_dir)
    if not root.exists() or not root.is_dir():
        missing.append(f"каталог приложения: {root}")

    if missing:
        return _result(
            "Компоненты приложения", "ERROR",
            "Не обнаружены необходимые компоненты: " + ", ".join(missing),
            "Проверьте целостность установки приложения.",
        )
    return _result(
        "Компоненты приложения", "OK",
        "Ключевые модули приложения доступны для импорта.",
    )


def check_disk_space(path, minimum_mb=500, label="Свободное место"):
    """Проверяет свободное место на диске, содержащем указанный путь."""
    try:
        usage = shutil.disk_usage(Path(path))
        free_mb = usage.free / (1024 * 1024)
        if free_mb < minimum_mb:
            return _result(
                label, "WARNING",
                f"Свободно {free_mb:.0f} МБ; рекомендуемый минимум — {minimum_mb} МБ.",
                "Освободите место на соответствующем диске.",
            )
        return _result(label, "OK", f"Свободно {free_mb:.0f} МБ.")
    except OSError as exc:
        return _result(
            label, "ERROR", f"Не удалось проверить диск: {exc}",
            "Проверьте доступность диска и каталога.",
        )


def run_diagnostics(ollama_url, selected_model, db_path, appdata_dir,
                    data_dir, app_dir, timeout=3, minimum_free_mb=500):
    """Выполняет набор проверок; сетевой запрос Ollama выполняется один раз."""
    try:
        available_models = _fetch_ollama_tags(ollama_url, timeout)
        ollama_result = _result(
            "Ollama", "OK", f"HTTP API доступен: {ollama_url.rstrip('/')}/api/tags"
        )
    except (urllib.error.URLError, TimeoutError, OSError, ValueError, RuntimeError) as exc:
        available_models = None
        ollama_result = _result(
            "Ollama", "ERROR", f"Не удалось получить ответ от Ollama: {exc}",
            "Запустите Ollama и проверьте адрес сервера и порт 11434.",
        )

    return [
        ollama_result,
        check_model(selected_model, available_models),
        check_sqlite(db_path),
        check_appdata(appdata_dir, data_dir),
        check_components(app_dir),
        check_disk_space(data_dir, minimum_free_mb, "Свободное место (данные)"),
        check_disk_space(app_dir, minimum_free_mb, "Свободное место (приложение)"),
    ]


def format_report(results):
    """Возвращает отчёт в UTF-8-совместимом текстовом формате."""
    lines = [
        "My AI Assistant — диагностический отчёт",
        f"Дата: {datetime.now().astimezone().isoformat(timespec='seconds')}",
        "",
    ]
    for item in results:
        lines.extend([
            f"[{item['status']}] {item['name']}",
            f"Описание: {item['description']}",
            f"Рекомендация: {item['recommendation'] or 'Не требуется.'}",
            "",
        ])
    return "\n".join(lines)
