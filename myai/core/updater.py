"""Проверка релизов GitHub и загрузка установщика с проверкой SHA-256."""

import hashlib
import json
import re
import urllib.request
from pathlib import Path

from ..config import DATA_DIR
from ..version import GITHUB_LATEST_API, UPDATE_USER_AGENT, version_tuple

MAX_INSTALLER_BYTES = 700 * 1024 * 1024
_INSTALLER_NAME_RE = r"MyAIAssistant_Setup_[0-9]+\.[0-9]+\.[0-9]+\.exe"


def check_latest_release():
    request = urllib.request.Request(
        GITHUB_LATEST_API,
        headers={
            "Accept": "application/vnd.github+json",
            "User-Agent": UPDATE_USER_AGENT,
            "X-GitHub-Api-Version": "2022-11-28",
        },
    )
    with urllib.request.urlopen(request, timeout=20) as response:
        release = json.loads(response.read().decode("utf-8"))
    if not isinstance(release, dict):
        raise ValueError("GitHub вернул неожиданный формат ответа.")
    if release.get("draft") or release.get("prerelease"):
        raise ValueError("Последний релиз помечен как черновик или предварительная версия.")
    assets = release.get("assets", [])
    installer = next(
        (a for a in assets if re.fullmatch(_INSTALLER_NAME_RE, str(a.get("name", "")), re.IGNORECASE)),
        None,
    )
    checksum = next(
        (a for a in assets if str(a.get("name", "")) == str(installer.get("name", "")) + ".sha256"),
        None,
    ) if installer else None
    if not installer or not checksum:
        raise ValueError("В GitHub Release не найдены соответствующие друг другу установщик и файл SHA-256.")
    release_version = version_tuple(release.get("tag_name", ""))
    installer_version = version_tuple(installer.get("name", ""))
    if release_version != installer_version:
        raise ValueError("Версия установщика не совпадает с тегом GitHub Release.")
    result = {
        "tag": str(release.get("tag_name", "")),
        "name": str(release.get("name", "")),
        "html_url": str(release.get("html_url", "")),
        "installer_name": str(installer.get("name", "")),
        "installer_url": str(installer.get("browser_download_url", "")),
        "installer_size": int(installer.get("size", 0) or 0),
        "checksum_name": str(checksum.get("name", "")),
        "checksum_url": str(checksum.get("browser_download_url", "")),
    }
    if not result["tag"] or not result["installer_url"].startswith("https://") or not result["checksum_url"].startswith("https://"):
        raise ValueError("Ссылка или версия релиза некорректны.")
    return result


def _download(url, destination, max_bytes, progress_cb=None):
    request = urllib.request.Request(
        url,
        headers={"User-Agent": UPDATE_USER_AGENT, "Accept": "application/octet-stream"},
    )
    total = 0
    digest = hashlib.sha256() if destination.suffix.lower() == ".exe" else None
    with urllib.request.urlopen(request, timeout=60) as response, open(destination, "wb") as output:
        content_length = int(response.headers.get("Content-Length", "0") or 0)
        if content_length > max_bytes:
            raise ValueError("Размер загружаемого файла превышает допустимый предел.")
        while True:
            chunk = response.read(1024 * 1024)
            if not chunk:
                break
            total += len(chunk)
            if total > max_bytes:
                raise ValueError("Загружаемый файл оказался слишком большим.")
            output.write(chunk)
            if digest:
                digest.update(chunk)
            if content_length and progress_cb:
                progress_cb(min(99, int(total * 100 / content_length)))
    if total == 0:
        raise ValueError("GitHub вернул пустой файл.")
    return digest.hexdigest() if digest else None


def download_release(release, progress_cb=None, update_dir=None):
    """Скачивает установщик, сверяет SHA-256 и возвращает путь к нему."""
    directory = Path(update_dir) if update_dir else DATA_DIR / "Updates"
    directory.mkdir(parents=True, exist_ok=True)
    installer_path = directory / Path(release["installer_name"]).name
    checksum_path = directory / Path(release["checksum_name"]).name
    try:
        actual_hash = _download(release["installer_url"], installer_path, MAX_INSTALLER_BYTES, progress_cb)
        _download(release["checksum_url"], checksum_path, 4096)
        checksum_text = checksum_path.read_text(encoding="utf-8-sig", errors="replace")
        match = re.search(r"\b([0-9a-fA-F]{64})\b", checksum_text)
        if not match:
            raise ValueError("Файл контрольной суммы имеет неверный формат.")
        if actual_hash.lower() != match.group(1).lower():
            raise ValueError("SHA-256 не совпадает. Установщик не будет запущен.")
        if progress_cb:
            progress_cb(100)
        return installer_path
    except Exception:
        for partial_path in (installer_path, checksum_path):
            try:
                partial_path.unlink(missing_ok=True)
            except OSError:
                pass
        raise
