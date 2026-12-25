"""Регрессионные тесты голосовых воркеров без реального микрофона и PowerShell."""

import json
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from myai.workers import voice_workers


class FakeProcess:
    def __init__(self, returncode=0, stderr=b""):
        self.returncode = returncode
        self.stderr = stderr
        self.terminated = False

    def communicate(self):
        return None, self.stderr

    def poll(self):
        return None if not self.terminated else -15

    def terminate(self):
        self.terminated = True


class VoiceWorkerTests(unittest.TestCase):
    def test_success_emits_empty_error(self):
        process = FakeProcess()
        worker = voice_workers.VoiceWorker("Привет")
        results = []
        worker.finished_voice.connect(results.append)

        with patch.object(voice_workers, "prepare_speech", return_value=["fake-command"]), \
             patch.object(voice_workers.subprocess, "Popen", return_value=process):
            worker.run()

        self.assertEqual(results, [""])

    def test_nonzero_exit_emits_stderr(self):
        process = FakeProcess(returncode=1, stderr="ошибка синтеза".encode("utf-8"))
        worker = voice_workers.VoiceWorker("Привет")
        results = []
        worker.finished_voice.connect(results.append)

        with patch.object(voice_workers, "prepare_speech", return_value=["fake-command"]), \
             patch.object(voice_workers.subprocess, "Popen", return_value=process):
            worker.run()

        self.assertEqual(results, ["ошибка синтеза"])

    def test_prepare_failure_is_reported(self):
        worker = voice_workers.VoiceWorker("Привет")
        results = []
        worker.finished_voice.connect(results.append)

        with patch.object(voice_workers, "prepare_speech", side_effect=RuntimeError("ошибка подготовки")):
            worker.run()

        self.assertEqual(results, ["ошибка подготовки"])

    def test_stop_terminates_running_process(self):
        worker = voice_workers.VoiceWorker("Привет")
        process = FakeProcess()
        worker.process = process

        worker.stop()

        self.assertTrue(worker._stopped)
        self.assertTrue(process.terminated)


class VoiceInputWorkerTests(unittest.TestCase):
    def _fake_modules(self, recognizer, stream_factory):
        vosk = types.ModuleType("vosk")
        vosk.Model = lambda path: object()
        vosk.KaldiRecognizer = lambda model, rate: recognizer

        sounddevice = types.ModuleType("sounddevice")
        sounddevice.RawInputStream = stream_factory
        return vosk, sounddevice

    def test_missing_model_emits_clear_error(self):
        recognizer = object()
        vosk, sounddevice = self._fake_modules(recognizer, lambda **kwargs: None)
        worker = voice_workers.VoiceInputWorker(Path(tempfile.gettempdir()) / "missing-vosk-model")
        errors = []
        worker.failed.connect(errors.append)

        with patch.dict(sys.modules, {"vosk": vosk, "sounddevice": sounddevice}):
            worker.run()

        self.assertEqual(len(errors), 1)
        self.assertIn("Не найдена русская модель", errors[0])

    def test_recognized_speech_is_emitted(self):
        class Recognizer:
            def AcceptWaveform(self, data):
                return True

            def Result(self):
                return json.dumps({"text": "привет мир"}, ensure_ascii=False)

            def FinalResult(self):
                return json.dumps({"text": ""})

        class Stream:
            def __init__(self, callback, **kwargs):
                self.callback = callback

            def __enter__(self):
                self.callback(b"audio", 1, None, None)
                return self

            def __exit__(self, exc_type, exc, tb):
                return False

        recognizer = Recognizer()
        vosk, sounddevice = self._fake_modules(recognizer, Stream)
        with tempfile.TemporaryDirectory() as model_dir:
            worker = voice_workers.VoiceInputWorker(model_dir)
            recognized = []
            listening = []
            errors = []
            worker.recognized.connect(recognized.append)
            worker.listening.connect(listening.append)
            worker.failed.connect(errors.append)

            with patch.dict(sys.modules, {"vosk": vosk, "sounddevice": sounddevice}):
                worker.run()

        self.assertEqual(recognized, ["привет мир"])
        self.assertEqual(listening, [True, False])
        self.assertEqual(errors, [])

    def test_microphone_error_is_reported(self):
        class BrokenStream:
            def __init__(self, **kwargs):
                raise RuntimeError("микрофон недоступен")

        recognizer = object()
        vosk, sounddevice = self._fake_modules(recognizer, BrokenStream)
        with tempfile.TemporaryDirectory() as model_dir:
            worker = voice_workers.VoiceInputWorker(model_dir)
            errors = []
            listening = []
            worker.failed.connect(errors.append)
            worker.listening.connect(listening.append)

            with patch.dict(sys.modules, {"vosk": vosk, "sounddevice": sounddevice}):
                worker.run()

        self.assertEqual(len(errors), 1)
        self.assertIn("микрофон недоступен", errors[0])
        self.assertEqual(listening, [True, False])


if __name__ == "__main__":
    unittest.main()
