"""Безопасное извлечение текста из документов и работа с текстовыми файлами."""

import csv
import io
import os
import shutil
from pathlib import Path

DOCUMENT_MAX_BYTES = 15 * 1024 * 1024
DOCUMENT_MAX_CHARS = 100_000
TEXT_FILE_MAX_BYTES = 2_000_000
TEXT_FILE_MAX_CHARS = 50_000

TEXT_EXTENSIONS = {
    ".txt", ".md", ".py", ".json", ".yaml", ".yml",
    ".csv", ".log", ".ini", ".xml", ".html", ".css", ".js",
}
DOCUMENT_EXTENSIONS = TEXT_EXTENSIONS | {".pdf", ".docx", ".xlsx"}



ATTACHED_DOCUMENT_CONTEXT_MAX_CHARS = 40_000


def build_attached_document_context(items, max_chars=ATTACHED_DOCUMENT_CONTEXT_MAX_CHARS):
    """Формирует ограниченный по размеру контекст вложений с явной пометкой сокращений."""
    if not items:
        return "", []

    budget = max(0, int(max_chars))
    names = [Path(str(item.get("name", "Документ"))).name or "Документ" for item in items]
    wrappers = [f"\n\n--- НАЧАЛО ДОКУМЕНТА: {name} ---\n" for name in names]
    endings = ["\n--- КОНЕЦ ДОКУМЕНТА ---" for _ in items]
    overhead = sum(len(a) + len(b) for a, b in zip(wrappers, endings))
    if overhead >= budget:
        compact = "\n".join(f"[{name}: текст не включён — превышен общий лимит вложений]" for name in names)
        return compact[:budget], names

    per_document = max(0, (budget - overhead) // len(items))
    blocks = []
    truncated = []
    for item, name, start, end in zip(items, names, wrappers, endings):
        content = str(item.get("text", ""))
        marker = "\n[СОДЕРЖИМОЕ СОКРАЩЕНО: достигнут общий лимит контекста вложений]\n"
        if len(content) > per_document:
            available = max(0, per_document - len(marker))
            content = content[:available] + marker[:per_document - available]
            truncated.append(name)
        blocks.append(start + content + end)

    result = "".join(blocks)
    if len(result) > budget:
        result = result[:budget]
        if not truncated:
            truncated = names
    return result, truncated

def extract_document_text(file_path):
    """Извлекает текст из поддерживаемых документов. Исходный файл не изменяется."""
    path = Path(file_path)
    if not path.is_file():
        raise ValueError("Файл не найден.")
    if path.stat().st_size > DOCUMENT_MAX_BYTES:
        raise ValueError("Файл больше 15 МБ. Для безопасности обработка ограничена.")

    suffix = path.suffix.casefold()
    if suffix == ".pdf":
        try:
            from pypdf import PdfReader
        except ImportError as exc:
            raise RuntimeError("Для PDF установи библиотеку: python -m pip install pypdf") from exc
        reader = PdfReader(str(path))
        chunks = []
        for page_number, page in enumerate(reader.pages[:80], start=1):
            page_text = page.extract_text() or ""
            if page_text.strip():
                chunks.append(f"[Страница {page_number}]\n{page_text}")
            if sum(len(x) for x in chunks) >= DOCUMENT_MAX_CHARS:
                break
        text = "\n\n".join(chunks)

    elif suffix == ".docx":
        try:
            from docx import Document
        except ImportError as exc:
            raise RuntimeError("Для DOCX установи библиотеку: python -m pip install python-docx") from exc
        doc = Document(str(path))
        chunks = [p.text for p in doc.paragraphs if p.text.strip()]
        for table_index, table in enumerate(doc.tables, start=1):
            chunks.append(f"[Таблица {table_index}]")
            for row in table.rows[:1000]:
                chunks.append(" | ".join(cell.text.replace("\n", " / ") for cell in row.cells))
        text = "\n".join(chunks)

    elif suffix == ".xlsx":
        try:
            from openpyxl import load_workbook
        except ImportError as exc:
            raise RuntimeError("Для XLSX установи библиотеку: python -m pip install openpyxl") from exc
        workbook = load_workbook(str(path), read_only=True, data_only=True)
        chunks = []
        try:
            for sheet in workbook.worksheets[:30]:
                chunks.append(f"[Лист: {sheet.title}]")
                for row_index, row in enumerate(sheet.iter_rows(values_only=True), start=1):
                    values = ["" if value is None else str(value) for value in row]
                    if any(values):
                        chunks.append(" | ".join(values))
                    if row_index >= 5000 or sum(len(x) for x in chunks) >= DOCUMENT_MAX_CHARS:
                        break
                if sum(len(x) for x in chunks) >= DOCUMENT_MAX_CHARS:
                    break
        finally:
            workbook.close()
        text = "\n".join(chunks)

    elif suffix == ".csv":
        raw = path.read_bytes()
        decoded = None
        for encoding in ("utf-8-sig", "cp1251", "utf-16"):
            try:
                decoded = raw.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        if decoded is None:
            decoded = raw.decode("utf-8", errors="replace")
        rows = csv.reader(io.StringIO(decoded))
        text = "\n".join(" | ".join(row) for row in list(rows)[:5000])

    elif suffix in TEXT_EXTENSIONS:
        text = path.read_text(encoding="utf-8-sig", errors="replace")

    else:
        raise ValueError("Формат не поддерживается. Доступны PDF, DOCX, XLSX, CSV и текстовые файлы.")

    text = text[:DOCUMENT_MAX_CHARS].strip()
    if not text:
        raise ValueError("В документе не найден извлекаемый текст. Возможно, PDF состоит из сканов.")
    return text


def list_directory(folder, max_entries=2000, name_filter=""):
    """Возвращает отсортированный список путей в папке с фильтрацией до среза."""
    needle = (name_filter or "").casefold().strip()
    entries = sorted(Path(folder).iterdir(), key=lambda x: (not x.is_dir(), x.name.casefold()))
    result = []
    for path in entries:
        if needle and needle not in path.name.casefold():
            continue
        try:
            path.stat()  # отсекаем битые ссылки и исчезнувшие файлы
        except OSError:
            continue
        result.append(path)
        if len(result) >= max_entries:
            break
    return result


def read_text_file(path, max_bytes=TEXT_FILE_MAX_BYTES, max_chars=TEXT_FILE_MAX_CHARS):
    """Читает текстовый файл с ограничениями размера."""
    target = Path(path)
    if not target.is_file():
        raise ValueError("Файл не найден.")
    if target.stat().st_size > max_bytes:
        raise ValueError(f"Файл больше {max_bytes // 1_000_000} МБ. Чтение ограничено ради безопасности.")
    return target.read_text(encoding="utf-8")[:max_chars]


def read_text_file_preview(path, max_bytes=TEXT_FILE_MAX_BYTES, max_chars=TEXT_FILE_MAX_CHARS):
    """Предпросмотр текстового файла с мягкой заменой некорректных символов."""
    target = Path(path)
    if target.stat().st_size > max_bytes:
        raise ValueError("Файл больше 2 МБ. Предпросмотр ограничен ради безопасности и производительности.")
    return target.read_text(encoding="utf-8", errors="replace")[:max_chars]


def encode_utf8_limited(data, max_bytes=TEXT_FILE_MAX_BYTES):
    encoded = str(data).encode("utf-8")
    if len(encoded) > max_bytes:
        raise ValueError("Размер файла ограничен 2 МБ.")
    return encoded


def write_new_text_file(path, data, max_bytes=TEXT_FILE_MAX_BYTES):
    """Создаёт новый файл без перезаписи существующего."""
    target = Path(path)
    encoded = encode_utf8_limited(data, max_bytes)
    if target.exists():
        raise FileExistsError(f"{target} уже существует. Перезапись запрещена.")
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("x", encoding="utf-8", newline="") as handle:
        handle.write(encoded.decode("utf-8"))
    return target


def update_text_file_with_backup(path, data, max_bytes=TEXT_FILE_MAX_BYTES):
    """Обновляет обычный файл атомарно; резервная копия создаётся эксклюзивно."""
    import tempfile

    target = Path(path)
    encoded = encode_utf8_limited(data, max_bytes)
    if target.is_symlink():
        raise ValueError("Редактирование символических ссылок запрещено.")
    if not target.is_file():
        raise FileNotFoundError("Исходный файл не найден.")

    backup = target.with_name(target.name + ".bak")
    try:
        backup_handle = backup.open("xb")
    except FileExistsError:
        raise FileExistsError(
            f"{backup.name} уже существует и не будет перезаписан. "
            "Перемести или переименуй старую копию вручную."
        )

    temp_path = None
    try:
        before = target.stat()
        with target.open("rb") as source, backup_handle:
            shutil.copyfileobj(source, backup_handle, length=1024 * 1024)
            backup_handle.flush()
            os.fsync(backup_handle.fileno())

        after_backup = target.stat()
        if (before.st_size, before.st_mtime_ns) != (after_backup.st_size, after_backup.st_mtime_ns):
            raise RuntimeError("Исходный файл изменился во время создания резервной копии. Изменения отменены.")

        fd, raw_temp = tempfile.mkstemp(prefix=f".{target.name}.", suffix=".tmp", dir=str(target.parent))
        temp_path = Path(raw_temp)
        with os.fdopen(fd, "wb") as handle:
            handle.write(encoded)
            handle.flush()
            os.fsync(handle.fileno())

        current = target.stat()
        if (after_backup.st_size, after_backup.st_mtime_ns) != (current.st_size, current.st_mtime_ns):
            raise RuntimeError("Исходный файл изменился перед сохранением. Изменения отменены.")

        os.replace(str(temp_path), str(target))
        temp_path = None
    finally:
        if temp_path is not None:
            try:
                temp_path.unlink(missing_ok=True)
            except OSError:
                pass
    return backup
