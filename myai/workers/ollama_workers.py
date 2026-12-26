"""Фоновые запросы к локальному Ollama: потоковый чат, авто-память, список моделей."""

import json
import urllib.error
import urllib.request

from PySide6.QtCore import QThread, QObject, Signal

from ..core.ollama import (
    AUTO_MEMORY_INSTRUCTION, build_chat_request,
    fetch_models, parse_auto_memory_response, read_error_message,
)
from ..core.model_providers import build_cloud_request, cloud_stream_content, fetch_cloud_models, open_cloud_request, parse_cloud_error, verify_cloud_connection



class ModelSignals(QObject):
    ready = Signal(list, str)


class ModelFetchWorker(QThread):
    ready = Signal(list, str)

    def run(self):
        try:
            self.ready.emit(fetch_models(), "")
        except Exception as exc:
            self.ready.emit([], str(exc))


class CloudVerifyWorker(QThread):
    completed_check = Signal(bool, str)

    def __init__(self, settings, api_key, parent=None):
        super().__init__(parent)
        self.settings = dict(settings)
        self.api_key = api_key

    def run(self):
        try:
            verify_cloud_connection(self.settings, self.api_key)
            self.completed_check.emit(True, "")
        except Exception as exc:
            self.completed_check.emit(False, str(exc))


class CloudModelsFetchWorker(QThread):
    completed_models = Signal(list, str)

    def __init__(self, settings, api_key, parent=None):
        super().__init__(parent)
        self.settings = dict(settings)
        self.api_key = api_key

    def run(self):
        try:
            self.completed_models.emit(fetch_cloud_models(self.settings, self.api_key), "")
        except Exception as exc:
            self.completed_models.emit([], str(exc))


class ChatWorker(QThread):
    piece = Signal(str)
    finished_text = Signal(str)
    failed = Signal(str)

    def __init__(self, model, messages, timeout=600, provider_settings=None, api_key="", generation_settings=None):
        super().__init__()
        self.model = model
        self.messages = messages
        self.timeout = timeout
        self.provider_settings = provider_settings or {"provider": "ollama"}
        self.api_key = api_key
        self.generation_settings = dict(generation_settings or {})
        self._stop_requested = False
        self._request = None

    @property
    def was_cancelled(self):
        """Whether the current generation was explicitly cancelled by the user."""
        return self._stop_requested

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
            completed = False
            is_cloud = self.provider_settings.get("provider") == "openai_compatible"
            if is_cloud:
                request = build_cloud_request(
                    self.provider_settings, self.api_key, self.messages, stream=True,
                    generation_settings=self.generation_settings,
                )
                self._request = open_cloud_request(request, timeout=self.timeout)
                with self._request as response:
                    for raw_line in response:
                        if self._stop_requested:
                            break
                        part, done = cloud_stream_content(raw_line)
                        if part:
                            answer += part
                            self.piece.emit(part)
                        if done:
                            completed = True
                            break
            else:
                options = {
                    "temperature": float(self.generation_settings.get("temperature", 0.7)),
                    "top_p": float(self.generation_settings.get("top_p", 0.9)),
                    "num_ctx": int(self.generation_settings.get("num_ctx", 4096)),
                    "num_predict": int(self.generation_settings.get("max_tokens", 2048)),
                }
                request = build_chat_request(self.model, self.messages, stream=True, options=options)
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
                        if item.get("done") is True:
                            completed = True
                            break
            if not self._stop_requested and not completed:
                provider_name = "облачной модели" if is_cloud else "Ollama"
                raise RuntimeError(
                    f"Поток ответа от {provider_name} завершился до маркера окончания. "
                    "Частичный ответ не сохранён."
                )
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
