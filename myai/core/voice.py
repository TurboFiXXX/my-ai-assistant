"""Локальное озвучивание и получение списка голосов Windows через System.Speech."""

import base64
import json
import subprocess

_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_POWERSHELL = ["powershell.exe", "-NoProfile", "-NonInteractive", "-ExecutionPolicy", "Bypass", "-Command"]


def installed_windows_voices(timeout=12):
    script = (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        "$s.GetInstalledVoices() | ForEach-Object { "
        "$v=$_.VoiceInfo; "
        "[PSCustomObject]@{Name=$v.Name; Culture=$v.Culture.Name; Gender=$v.Gender.ToString()} "
        "} | ConvertTo-Json -Compress; $s.Dispose()"
    )
    try:
        result = subprocess.run(
            _POWERSHELL + [script],
            capture_output=True, text=True, timeout=timeout,
            creationflags=_NO_WINDOW
        )
        if result.returncode != 0 or not result.stdout.strip():
            return []
        data = json.loads(result.stdout.strip())
        if isinstance(data, dict):
            data = [data]
        voices = []
        for item in data:
            name = str(item.get("Name", "")).strip()
            if name:
                voices.append({
                    "name": name,
                    "culture": str(item.get("Culture", "")),
                    "gender": str(item.get("Gender", ""))
                })
        return voices
    except Exception:
        return []


def build_speak_script(text, voice="", rate=0, volume=100):
    """Формирует PowerShell-скрипт; текст и имя голоса передаются через Base64."""
    rate = max(-10, min(10, int(rate)))
    volume = max(0, min(100, int(volume)))
    encoded = base64.b64encode(str(text).encode("utf-8")).decode("ascii")
    encoded_voice = base64.b64encode(str(voice or "").encode("utf-8")).decode("ascii")
    return (
        "Add-Type -AssemblyName System.Speech; "
        "$s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
        f"$t = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{encoded}')); "
        f"$v = [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String('{encoded_voice}')); "
        "if ($v) { try { $s.SelectVoice($v) } catch {} } "
        f"$s.Rate = {rate}; $s.Volume = {volume}; "
        "$s.Speak($t); $s.Dispose()"
    )


def prepare_speech(text, voice="", rate=0, volume=100):
    """Возвращает команду запуска озвучивания и объект процесса (ещё не запущенный)."""
    return _POWERSHELL + [build_speak_script(text, voice, rate, volume)]


def has_wake_word(text, name="Алекс"):
    """Проверяет наличие ключевого слова активации в распознанной фразе."""
    value = " ".join(str(text or "").casefold().split())
    wake = " ".join(str(name or "Алекс").casefold().split())
    return bool(wake) and wake in value


def strip_wake_word(text, name="Алекс"):
    """Удаляет ключевое слово из начала или конца фразы."""
    value = " ".join(str(text or "").split())
    wake = " ".join(str(name or "Алекс").split())
    if not wake:
        return value
    low = value.casefold()
    wake_low = wake.casefold()
    for sep in (", ", ",", " "):
        prefix = wake_low + sep
        if low.startswith(prefix):
            return value[len(prefix):].strip(" ,.!?")
    if low.endswith(" " + wake_low):
        return value[:-(len(wake) + 1)].strip(" ,.!?")
    return value


def is_confident_transcript(text, sensitivity=60):
    """Отсекает короткий шум; порог чувствительности 0..100."""
    value = " ".join(str(text or "").split()).strip()
    if not value:
        return False
    min_len = 4 if int(sensitivity) >= 70 else 2 if int(sensitivity) >= 30 else 1
    return len(value) >= min_len


class WakeWordListener:
    """Локальный цикл Vosk: ищет ключевое слово и сохраняет фразу для UI.

    Не выполняет действий и не работает после закрытия приложения:
    запускается и останавливается пользователем через кнопку в интерфейсе.
    """

    def __init__(self, wake_word="Алекс", sensitivity=60, timeout=8, model_path=None):
        self.wake_word = wake_word or "Алекс"
        self.sensitivity = int(sensitivity)
        self.timeout = int(timeout)
        self.model_path = model_path
        self._stop = None
        self._thread = None
        self._phrase = None
        self._error = ""
        self._active = False

    @property
    def active(self):
        return self._active and self._thread is not None and self._thread.is_alive()

    def take_phrase(self):
        phrase = self._phrase
        self._phrase = None
        return {"text": phrase or "", "error": self._error, "active": self.active}

    def stop(self):
        if self._stop is not None:
            self._stop.set()
        if self._thread is not None:
            self._thread.join(timeout=1.5)
        self._thread = None
        self._stop = None
        self._active = False

    def start(self):
        import queue
        import threading
        import time
        from ..config import vosk_model_candidates

        self.stop()
        self._error = ""
        self._phrase = None
        path = self.model_path or next((p for p in vosk_model_candidates() if p.is_dir()), None)
        if path is None:
            self._error = "Модель vosk-model-small-ru-0.22 не найдена"
            return self.take_phrase()
        try:
            from vosk import KaldiRecognizer, Model
            import sounddevice as sd
            model = Model(str(path))
            recognizer = KaldiRecognizer(model, 16000)
            recognizer.SetWords(False)
        except Exception as exc:
            self._error = str(exc)
            return self.take_phrase()

        self._stop = threading.Event()
        self._active = True
        audio_queue = queue.Queue()

        def callback(indata, _frames, _time_info, _status):
            if not self._stop.is_set():
                audio_queue.put(bytes(indata))

        def loop():
            try:
                with sd.RawInputStream(
                    samplerate=16000, blocksize=8000, dtype="int16", channels=1, callback=callback
                ):
                    while not self._stop.is_set():
                        try:
                            data = audio_queue.get(timeout=0.25)
                        except queue.Empty:
                            continue
                        if recognizer.AcceptWaveform(data):
                            text = str(json.loads(recognizer.Result()).get("text", "")).strip()
                            if is_confident_transcript(text, self.sensitivity) and has_wake_word(text, self.wake_word):
                                self._phrase = text
                                time.sleep(0.6)
            except Exception as exc:
                self._error = str(exc)
            finally:
                self._active = False

        self._thread = threading.Thread(target=loop, daemon=True)
        self._thread.start()
        return self.take_phrase()


def voice_confirm_kind(text):
    """Классифицирует короткий голосовой ответ на переспрос: yes/no/None."""
    value = " ".join(str(text or "").casefold().split())
    if not value:
        return None
    yes = ("да", "да да", "подтверждаю", "подтверди", "согласен", "согласна", "выполни", "ок", "окей", "хорошо",
           "yes", "yeah", "yep", "confirm", "approve", "ok", "okay", "sure", "do it")
    no = ("нет", "не надо", "отмена", "отмени", "откажись", "не выполняй",
          "no", "nope", "cancel", "deny", "don't", "stop")
    if value in yes or any(value.startswith(word + " ") or value.endswith(" " + word) for word in yes if len(word) > 2):
        return "yes"
    if value in no or any(value.startswith(word + " ") or value.endswith(" " + word) for word in no if len(word) > 2):
        return "no"
    return None
