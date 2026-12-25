"""Хранение API-ключей с шифрованием Windows DPAPI (привязка к профилю пользователя)."""

import ctypes
import os
import tempfile
from ctypes import wintypes
from pathlib import Path

from ..config import DATA_DIR

_KEY_FILE = DATA_DIR / "cloud_api_key.dpapi"
_CRYPTPROTECT_UI_FORBIDDEN = 0x1


class _DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]


def _blob(raw: bytes):
    buffer = ctypes.create_string_buffer(raw)
    return _DATA_BLOB(len(raw), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_byte))), buffer


def _dpapi_transform(raw: bytes, protect: bool) -> bytes:
    if os.name != "nt":
        raise RuntimeError("Безопасное хранилище API-ключей доступно в Windows.")
    crypt = ctypes.windll.crypt32
    kernel = ctypes.windll.kernel32
    crypt.CryptProtectData.argtypes = [
        ctypes.POINTER(_DATA_BLOB), wintypes.LPCWSTR, ctypes.c_void_p,
        ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_DATA_BLOB)
    ]
    crypt.CryptProtectData.restype = wintypes.BOOL
    crypt.CryptUnprotectData.argtypes = [
        ctypes.POINTER(_DATA_BLOB), ctypes.POINTER(wintypes.LPWSTR),
        ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD,
        ctypes.POINTER(_DATA_BLOB)
    ]
    crypt.CryptUnprotectData.restype = wintypes.BOOL
    kernel.LocalFree.argtypes = [ctypes.c_void_p]
    kernel.LocalFree.restype = ctypes.c_void_p
    source, source_buffer = _blob(raw)
    target = _DATA_BLOB()
    if protect:
        ok = crypt.CryptProtectData(
            ctypes.byref(source), "My AI Assistant cloud API key", None, None, None,
            _CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(target)
        )
    else:
        ok = crypt.CryptUnprotectData(
            ctypes.byref(source), None, None, None, None,
            _CRYPTPROTECT_UI_FORBIDDEN, ctypes.byref(target)
        )
    if not ok:
        raise ctypes.WinError()
    try:
        return ctypes.string_at(target.pbData, target.cbData)
    finally:
        kernel.LocalFree(target.pbData)


def save_api_key(api_key: str) -> None:
    key = api_key.strip()
    if not key:
        delete_api_key()
        return
    encrypted = _dpapi_transform(key.encode("utf-8"), True)
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        prefix=f".{_KEY_FILE.name}.",
        suffix=".tmp",
        dir=DATA_DIR,
    )
    temporary = Path(temporary_name)
    try:
        # Close the file before os.replace: Windows does not allow replacing
        # a destination while another handle still has the temporary file open.
        with os.fdopen(descriptor, "wb") as stream:
            stream.write(encrypted)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, _KEY_FILE)
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass


def load_api_key() -> str:
    if not _KEY_FILE.exists():
        return ""
    return _dpapi_transform(_KEY_FILE.read_bytes(), False).decode("utf-8")


def delete_api_key() -> None:
    try:
        _KEY_FILE.unlink(missing_ok=True)
    except OSError:
        pass
