"""Проверки ограничения очереди аудиоблоков микрофона."""

import queue
import unittest

from myai.workers.voice_workers import AUDIO_QUEUE_MAX_CHUNKS, enqueue_audio_chunk


class AudioQueueTests(unittest.TestCase):
    def test_queue_capacity_is_bounded(self):
        audio_queue = queue.Queue(maxsize=AUDIO_QUEUE_MAX_CHUNKS)
        for index in range(AUDIO_QUEUE_MAX_CHUNKS):
            self.assertTrue(enqueue_audio_chunk(audio_queue, bytes([index % 256])))
        self.assertEqual(audio_queue.qsize(), AUDIO_QUEUE_MAX_CHUNKS)

    def test_full_queue_drops_new_chunk_without_blocking(self):
        audio_queue = queue.Queue(maxsize=1)
        self.assertTrue(enqueue_audio_chunk(audio_queue, b"first"))
        self.assertFalse(enqueue_audio_chunk(audio_queue, b"second"))
        self.assertEqual(audio_queue.get_nowait(), b"first")
        self.assertTrue(enqueue_audio_chunk(audio_queue, b"third"))
        self.assertEqual(audio_queue.get_nowait(), b"third")

    def test_empty_chunk_is_valid(self):
        audio_queue = queue.Queue(maxsize=1)
        self.assertTrue(enqueue_audio_chunk(audio_queue, b""))
        self.assertEqual(audio_queue.get_nowait(), b"")


if __name__ == "__main__":
    unittest.main()
