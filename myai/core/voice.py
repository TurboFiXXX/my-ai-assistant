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


def voice_confirm_kind(text):
    """Классифицирует короткий голосовой ответ на переспрос: yes/no/None."""
    value = " ".join(str(text or "").casefold().split())
    if not value:
        return None
    yes = ("да", "да да", "подтверждаю", "подтверди", "согласен", "согласна", "выполни", "ок", "окей", "хорошо", "yes")
    no = ("нет", "не надо", "отмена", "отмени", "откажись", "не выполняй", "no")
    if value in yes or any(value.startswith(word + " ") or value.endswith(" " + word) for word in yes if len(word) > 2):
        return "yes"
    if value in no or any(value.startswith(word + " ") or value.endswith(" " + word) for word in no if len(word) > 2):
        return "no"
    return None
