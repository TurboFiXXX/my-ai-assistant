"""Регрессионные тесты потокового воркера Ollama без запуска локального сервера."""

import unittest
from unittest.mock import patch

from myai.workers.ollama_workers import ChatWorker


class FakeResponse:
    def __init__(self, lines, on_read=None):
        self.lines = list(lines)
        self.on_read = on_read
        self.closed = False

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        self.close()

    def readline(self, limit=-1):
        if not self.lines:
            return b""
        line = self.lines.pop(0)
        if self.on_read:
            callback, self.on_read = self.on_read, None
            callback()
        return line[:limit] if limit >= 0 else line

    def close(self):
        self.closed = True


class ChatWorkerTests(unittest.TestCase):
    def run_worker(self, worker, response):
        pieces = []
        finished = []
        failed = []
        worker.piece.connect(pieces.append)
        worker.finished_text.connect(finished.append)
        worker.failed.connect(failed.append)
        with patch("myai.workers.ollama_workers.urllib.request.urlopen", return_value=response):
            worker.run()
        return pieces, finished, failed

    def test_stream_emits_pieces_and_combined_answer(self):
        response = FakeResponse([
            b'{"message":{"content":"Hello "}}\\n',
            b'{"message":{"content":"world"}}\\n',
        ])
        pieces, finished, failed = self.run_worker(ChatWorker("qwen3:8b", []), response)
        self.assertEqual(pieces, ["Hello ", "world"])
        self.assertEqual(finished, ["Hello world"])
        self.assertEqual(failed, [])

    def test_oversized_line_is_rejected(self):
        worker = ChatWorker("qwen3:8b", [])
        worker.MAX_LINE_BYTES = 4
        response = FakeResponse([b"12345"])
        _pieces, finished, failed = self.run_worker(worker, response)
        self.assertEqual(finished, [])
        self.assertEqual(len(failed), 1)
        self.assertIn("допустимый размер", failed[0])

    def test_total_stream_limit_is_rejected(self):
        worker = ChatWorker("qwen3:8b", [])
        worker.MAX_RESPONSE_BYTES = 5
        response = FakeResponse([b'{"message":{"content":"a"}}\\n'])
        _pieces, finished, failed = self.run_worker(worker, response)
        self.assertEqual(finished, [])
        self.assertEqual(len(failed), 1)

    def test_ollama_error_event_is_not_reported_as_success(self):
        response = FakeResponse([b'{"error":"model not found"}\\n'])
        _pieces, finished, failed = self.run_worker(ChatWorker("missing", []), response)
        self.assertEqual(finished, [])
        self.assertEqual(len(failed), 1)
        self.assertIn("model not found", failed[0])

    def test_cancelled_stream_keeps_received_text_for_ui_to_discard(self):
        worker = ChatWorker("qwen3:8b", [])
        response = FakeResponse(
            [
                b'{"message":{"content":"partial"}}\\n',
                b'{"message":{"content":"ignored"}}\\n',
            ],
            on_read=worker.stop,
        )
        pieces, finished, failed = self.run_worker(worker, response)
        self.assertTrue(worker.was_cancelled)
        self.assertEqual(pieces, ["partial"])
        self.assertEqual(finished, ["partial"])
        self.assertEqual(failed, [])


if __name__ == "__main__":
    unittest.main()
