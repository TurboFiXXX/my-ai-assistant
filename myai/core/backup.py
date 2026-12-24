"""Резервное копирование и восстановление пользовательских данных."""

import os
import shutil
import sqlite3
import stat
import tempfile
import zipfile
from pathlib import PurePosixPath
from datetime import datetime
from pathlib import Path

from ..config import DATA_DIR, DB_PATH, PERSONALITY_SETTINGS_PATH, THEME_SETTINGS_PATH, USER_FILES_DIR, VOICE_SETTINGS_PATH

ALLOWED_DATA_FILES = {
    "assistant_memory.db", "voice_settings.json",
    "personality_settings.json", "theme_settings.json",
}

# Проверяем архив до восстановления, чтобы ограничить расход диска и памяти.
MAX_BACKUP_ENTRIES = 10_000
MAX_BACKUP_ENTRY_BYTES = 256 * 1024 * 1024
MAX_BACKUP_TOTAL_BYTES = 1024 * 1024 * 1024
MAX_COMPRESSION_RATIO = 1_000


def _validate_archive_name(name):
    """Проверяет имя ZIP-элемента независимо от ОС."""
    if not name or "\\" in name or "\x00" in name or ":" in name:
        return False
    raw_parts = name.split("/")
    if any(part in ("", ".", "..") for part in raw_parts):
        return False
    path = PurePosixPath(name)
    if path.is_absolute():
        return False
    if name in ALLOWED_DATA_FILES:
        return True
    return len(path.parts) >= 2 and path.parts[0] == "Files"


def create_data_backup(destination=None):
    """Создаёт консистентный ZIP-архив пользовательских данных, не трогая оригиналы."""
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    backup_dir = DATA_DIR / "Backups"
    backup_dir.mkdir(parents=True, exist_ok=True)
    if destination is None:
        stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        destination = backup_dir / f"MyAI_backup_{stamp}.zip"
    destination = Path(destination)
    temp_db = backup_dir / "assistant_memory_backup.tmp.db"
    try:
        if DB_PATH.exists():
            src = sqlite3.connect(str(DB_PATH))
            dst = sqlite3.connect(str(temp_db))
            try:
                src.backup(dst)
                # Бэкап всегда сохраняем в rollback-режиме: архив из одного файла
                # должен проверяться через deserialize() и в 5.1.1, и здесь.
                try:
                    dst.execute("PRAGMA journal_mode = DELETE")
                except sqlite3.OperationalError:
                    pass
            finally:
                dst.close()
                src.close()
        with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
            if temp_db.exists():
                archive.write(temp_db, "assistant_memory.db")
            for name, path in (("voice_settings.json", VOICE_SETTINGS_PATH),
                               ("personality_settings.json", PERSONALITY_SETTINGS_PATH),
                               ("theme_settings.json", THEME_SETTINGS_PATH)):
                if path.is_file():
                    archive.write(path, name)
            if USER_FILES_DIR.exists():
                for file_path in USER_FILES_DIR.rglob("*"):
                    if file_path.is_file():
                        archive.write(file_path, (Path("Files") / file_path.relative_to(USER_FILES_DIR)).as_posix())
        return destination
    except Exception:
        try:
            destination.unlink(missing_ok=True)
        except Exception:
            pass
        raise
    finally:
        try:
            temp_db.unlink(missing_ok=True)
        except Exception:
            pass


def validate_backup_archive(archive_path):
    """Проверяет состав, размер, пути и целостность SQLite в архиве."""
    with zipfile.ZipFile(archive_path, "r") as archive:
        infos = archive.infolist()
        if not infos or len(infos) > MAX_BACKUP_ENTRIES:
            raise ValueError("Архив пуст или содержит слишком много элементов.")

        names = []
        seen = set()
        total_size = 0
        for info in infos:
            name = info.filename
            if not _validate_archive_name(name):
                raise ValueError("Архив содержит недопустимые пути.")
            if info.is_dir():
                raise ValueError("Архив содержит неожиданные записи каталогов.")
            # Windows обычно использует регистронезависимые имена файлов.
            normalized_name = "/".join(PurePosixPath(name).parts).casefold()
            if normalized_name in seen:
                raise ValueError("Архив содержит повторяющиеся имена файлов.")
            seen.add(normalized_name)

            mode = (info.external_attr >> 16) & 0xFFFF
            if stat.S_ISLNK(mode):
                raise ValueError("Архив содержит символическую ссылку.")
            if info.flag_bits & 0x1:
                raise ValueError("Зашифрованные архивы не поддерживаются.")
            if info.file_size < 0 or info.file_size > MAX_BACKUP_ENTRY_BYTES:
                raise ValueError("Один из файлов архива превышает допустимый размер.")
            total_size += info.file_size
            if total_size > MAX_BACKUP_TOTAL_BYTES:
                raise ValueError("Общий размер данных в архиве превышает допустимый предел.")
            if info.file_size > 1_000_000 and info.compress_size == 0:
                raise ValueError("Архив имеет подозрительный коэффициент сжатия.")
            if info.compress_size and info.file_size / info.compress_size > MAX_COMPRESSION_RATIO:
                raise ValueError("Архив имеет подозрительный коэффициент сжатия.")
            names.append(name)

        if not any(n in ALLOWED_DATA_FILES or n.startswith("Files/") for n in names):
            raise ValueError("В архиве не найдены данные My AI Assistant.")

        if "assistant_memory.db" in names:
            # Потоковая запись не загружает всю базу в оперативную память.
            with tempfile.TemporaryDirectory() as probe_dir:
                probe_path = Path(probe_dir) / "assistant_memory.db"
                with archive.open("assistant_memory.db", "r") as source, probe_path.open("wb") as target:
                    shutil.copyfileobj(source, target)
                probe = sqlite3.connect(str(probe_path))
                try:
                    result = probe.execute("PRAGMA quick_check").fetchone()
                    if not result or str(result[0]).casefold() != "ok":
                        raise ValueError("База данных в архиве повреждена.")
                finally:
                    probe.close()
        return names


def restore_data_backup(archive_path):
    """Записывает данные из архива; предварительный бэкап создаёт вызывающая сторона."""
    names = validate_backup_archive(archive_path)
    with zipfile.ZipFile(archive_path, "r") as archive:
        for name in names:
            if name in ALLOWED_DATA_FILES:
                target = DATA_DIR / name
            elif name.startswith("Files/"):
                rel = Path(name).relative_to("Files")
                if not rel.parts or ".." in rel.parts:
                    raise ValueError("Архив содержит недопустимые пути.")
                target = USER_FILES_DIR / rel
            else:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            temp = target.with_name(target.name + ".restore_tmp")
            temp.write_bytes(archive.read(name))
            os.replace(temp, target)
