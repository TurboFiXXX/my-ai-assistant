"""Фоновые запросы к локальному Ollama: потоковый чат, авто-память, список моделей."""

import json
import threading
import urllib.error
import urllib.request

from PySide6.QtCore import QThread, QObject, Signal

from ..core.ollama import (
    AUTO_MEMORY_INSTRUCTION, build_chat_request,
    fetch_models, parse_auto_memory_response, read_error_message,
)


class ModelSignals(QObject):
    ready = Signal(list, str)


class ModelFetchWorker(QThread):
    ready = Signal(list, str)

    def run(self):
        try:
            self.ready.emit(fetch_models(), "")
        except Exception as exc:
            self.ready.emit([], str(exc))


class ChatWorker(QThread):
    MAX_RESPONSE_BYTES = 8 * 1024 * 1024
    MAX_LINE_BYTES = 1024 * 1024

    piece = Signal(str)
    finished_text = Signal(str)
    failed = Signal(str)

    def __init__(self, model, messages, timeout=600):
        super().__init__()
        self.model = model
        self.messages = messages
        self.timeout = timeout
        self._stop_event = threading.Event()
        self._request = None

    @property
    def was_cancelled(self):
        return self._stop_event.is_set()

    def stop(self):
        self._stop_event.set()
        if self._request:
            try:
                self._request.close()
            except Exception:
                pass

    def run(self):
        answer_parts = []
        try:
            request = build_chat_request(self.model, self.messages, stream=True)
            self._request = urllib.request.urlopen(request, timeout=self.timeout)
            total_bytes = 0
            with self._request as response:
                while not self._stop_event.is_set():
                    raw_line = response.readline(self.MAX_LINE_BYTES + 1)
                    if not raw_line:
                        break
                    total_bytes += len(raw_line)
                    if len(raw_line) > self.MAX_LINE_BYTES or total_bytes > self.MAX_RESPONSE_BYTES:
                        raise ValueError("Ответ Ollama превысил допустимый размер 8 МБ и был остановлен.")
                    if not raw_line.strip():
                        continue
                    item = json.loads(raw_line.decode("utf-8"))
                    if isinstance(item, dict) and item.get("error"):
                        raise ValueError("Ollama: " + str(item["error"]))
                    part = item.get("message", {}).get("content", "")
                    if part:
                        answer_parts.append(part)
                        self.piece.emit(part)
            self.finished_text.emit("".join(answer_parts))
        except urllib.error.HTTPError as exc:
            if self._stop_event.is_set():
                self.finished_text.emit("".join(answer_parts))
            else:
                self.failed.emit("Не удалось получить ответ от Ollama:\n" + read_error_message(exc))
        except Exception as exc:
            if self._stop_event.is_set():
                self.finished_text.emit("".join(answer_parts))
            else:
                self.failed.emit("Не удалось получить ответ от Ollama:\n" + str(exc))
        finally:
            self._request = None

class AutoMemoryWorker(QThread):
    """Извлекает устойчивые, несекретные факты из сообщения пользователя локальной моделью."""
    finished_memories = Signal(list)

    def __init__(self, model, user_text):
        super().__init__()
        self.model = model
        self.user_text = user_text
        self.memories = []
        self._stop_requested = False
        self._request = None

    def stop(self):
        self._stop_requested = True
        if self._request:
            try:
                self._request.close()
            except Exception:
                pass

    def run(self):
        memories = []
        try:
            instruction = AUTO_MEMORY_INSTRUCTION + self.user_text[:3000]
            request = build_chat_request(
                self.model,
                [{"role": "user", "content": instruction}],
                stream=False,
                options={"temperature": 0.1},
                fmt="json",
            )
            self._request = urllib.request.urlopen(request, timeout=120)
            with self._request as response:
                raw_result = response.read(256 * 1024 + 1)
                if len(raw_result) > 256 * 1024:
                    raise ValueError("Ответ извлечения памяти превысил допустимый размер.")
                result = json.loads(raw_result.decode("utf-8"))
            if not self._stop_requested:
                memories = parse_auto_memory_response(result.get("message", {}).get("content", "{}"))
        except Exception:
            pass
        self.memories = memories
        if not self._stop_requested:
            self.finished_memories.emit(memories)
