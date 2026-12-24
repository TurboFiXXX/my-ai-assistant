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
