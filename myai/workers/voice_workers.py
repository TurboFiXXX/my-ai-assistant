"""Фоновые воркеры голосового вывода, распознавания речи и получения списка голосов."""

import json
import queue
import subprocess
import threading
from pathlib import Path

from PySide6.QtCore import QThread, Signal

from ..core.voice import installed_windows_voices, prepare_speech


AUDIO_QUEUE_MAX_CHUNKS = 32


def enqueue_audio_chunk(audio_queue, chunk):
    """Добавляет аудиоблок без блокировки callback микрофона."""
    try:
        audio_queue.put_nowait(chunk)
        return True
    except queue.Full:
        return False


class VoicesFetchWorker(QThread):
    ready = Signal(list)

    def run(self):
        self.ready.emit(installed_windows_voices())


class VoiceWorker(QThread):
    finished_voice = Signal(str)

    def __init__(self, text, voice="", rate=0, volume=100):
        super().__init__()
        self.text = text
        self.voice = voice
        self.rate = rate
        self.volume = volume
        self.process = None
        self._stopped = False

    def run(self):
        try:
            command = prepare_speech(self.text, self.voice, self.rate, self.volume)
            self.process = subprocess.Popen(
                command,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.PIPE,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
            )
            _, stderr = self.process.communicate()
            if self._stopped or self.process.returncode == 0:
                self.finished_voice.emit("")
            else:
                message = stderr.decode("utf-8", errors="replace").strip()
                self.finished_voice.emit(message or "Не удалось запустить системное озвучивание Windows.")
        except Exception as exc:
            self.finished_voice.emit(str(exc))

    def stop(self):
        self._stopped = True
        if self.process and self.process.poll() is None:
            self.process.terminate()


class VoiceInputWorker(QThread):
    recognized = Signal(str)
    failed = Signal(str)
    listening = Signal(bool)

    def __init__(self, model_path):
        super().__init__()
        self.model_path = Path(model_path)
        self._stop_event = threading.Event()

    def stop(self):
        self._stop_event.set()

    def run(self):
        try:
            from vosk import Model, KaldiRecognizer
            import sounddevice as sd
            if not self.model_path.is_dir():
                self.failed.emit(
                    "Не найдена русская модель распознавания речи. "
                    "Распакуй vosk-model-small-ru-0.22 в папку данных приложения или рядом с программой."
                )
                return

            model = Model(str(self.model_path))
            recognizer = KaldiRecognizer(model, 16000)
            audio_queue = queue.Queue(maxsize=AUDIO_QUEUE_MAX_CHUNKS)

            def callback(indata, frames, time_info, status):
                if not self._stop_event.is_set():
                    enqueue_audio_chunk(audio_queue, bytes(indata))

            self.listening.emit(True)
            with sd.RawInputStream(
                samplerate=16000,
                blocksize=8000,
                dtype="int16",
                channels=1,
                callback=callback
            ):
                while not self._stop_event.is_set():
                    try:
                        data = audio_queue.get(timeout=0.25)
                    except queue.Empty:
                        continue
                    if recognizer.AcceptWaveform(data):
                        result = json.loads(recognizer.Result()).get("text", "").strip()
                        if result:
                            self.recognized.emit(result)
                            self.listening.emit(False)
                            return

            final_text = json.loads(recognizer.FinalResult()).get("text", "").strip()
            if final_text:
                self.recognized.emit(final_text)
            else:
                self.failed.emit("Речь не распознана. Попробуй говорить чуть громче и ближе к микрофону.")
            self.listening.emit(False)
        except ImportError:
            self.failed.emit(
                "Не установлены компоненты распознавания. Выполни: "
                "python -m pip install vosk sounddevice"
            )
            self.listening.emit(False)
        except Exception as exc:
            self.failed.emit("Не удалось получить звук с микрофона: " + str(exc))
            self.listening.emit(False)
