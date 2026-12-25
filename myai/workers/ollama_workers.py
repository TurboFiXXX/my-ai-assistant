"""Фоновые запросы к локальному Ollama: потоковый чат, авто-память, список моделей."""

import json
import urllib.error
import urllib.request

from PySide6.QtCore import QThread, QObject, Signal

from ..core.ollama import (
    AUTO_MEMORY_INSTRUCTION, build_chat_request,
    fetch_models, parse_auto_memory_response, read_error_message,
)
from ..core.model_providers import build_cloud_request, cloud_stream_content, parse_cloud_error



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
    piece = Signal(str)
    finished_text = Signal(str)
    failed = Signal(str)

    def __init__(self, model, messages, timeout=600, provider_settings=None, api_key=""):
        super().__init__()
        self.model = model
        self.messages = messages
        self.timeout = timeout
        self.provider_settings = provider_settings or {"provider": "ollama"}
        self.api_key = api_key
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
        answer = ""
        try:
            if self.provider_settings.get("provider") == "openai_compatible":
                request = build_cloud_request(
                    self.provider_settings, self.api_key, self.messages, stream=True
                )
                self._request = urllib.request.urlopen(request, timeout=self.timeout)
                with self._request as response:
                    for raw_line in response:
                        if self._stop_requested:
                            break
                        part, done = cloud_stream_content(raw_line)
                        if part:
                            answer += part
                            self.piece.emit(part)
                        if done:
                            break
            else:
                request = build_chat_request(self.model, self.messages, stream=True)
                self._request = urllib.request.urlopen(request, timeout=self.timeout)
                with self._request as response:
                    for raw_line in response:
                        if self._stop_requested:
                            break
                        if not raw_line.strip():
                            continue
                        item = json.loads(raw_line.decode("utf-8"))
                        part = item.get("message", {}).get("content", "")
                        if part:
                            answer += part
                            self.piece.emit(part)
            self.finished_text.emit(answer)
        except urllib.error.HTTPError as exc:
            if self._stop_requested:
                self.finished_text.emit(answer)
            else:
                self.failed.emit(("Не удалось получить ответ от облачной модели:\n" + parse_cloud_error(exc)) if self.provider_settings.get("provider") == "openai_compatible" else ("Не удалось получить ответ от Ollama:\n" + read_error_message(exc)))
        except Exception as exc:
            if self._stop_requested:
                self.finished_text.emit(answer)
            else:
                self.failed.emit(("Не удалось получить ответ от облачной модели:\n" + str(exc)) if self.provider_settings.get("provider") == "openai_compatible" else ("Не удалось получить ответ от Ollama:\n" + str(exc)))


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
                result = json.loads(response.read().decode("utf-8"))
            if not self._stop_requested:
                memories = parse_auto_memory_response(result.get("message", {}).get("content", "{}"))
        except Exception:
            pass
        self.memories = memories
        if not self._stop_requested:
            self.finished_memories.emit(memories)
