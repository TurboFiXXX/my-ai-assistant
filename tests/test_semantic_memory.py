"""Проверки локального семантического поиска, связей памяти и фильтрации шума."""

import json
import tempfile
import unittest
from pathlib import Path

from myai.core import memory, ollama, semantic
from myai.core.database import Database


class SemanticEngineTests(unittest.TestCase):
    def test_normalization_and_stemming(self):
        self.assertEqual(semantic.normalize_text("  Привет,  ESP32!  "), "привет, esp32!")
        self.assertEqual(semantic.stem("подключение"), "подключ")
        self.assertEqual(semantic.stem("подключить"), "подключ")

    def test_similarity_finds_related_meaning(self):
        score = semantic.semantic_similarity(
            "как подключить микроконтроллер к сети?",
            "ESP32 подключён к Wi-Fi роутеру",
        )
        self.assertGreater(score, 0.25)
        unrelated = semantic.semantic_similarity(
            "как подключить микроконтроллер к сети?",
            "Дружелюбный тон общения и лёгкий юмор",
        )
        self.assertLess(unrelated, 0.15)

    def test_concepts_cover_synonyms(self):
        self.assertTrue(semantic.concepts_of("ноутбук") & semantic.concepts_of("компьютер"))
        self.assertTrue(semantic.concepts_of("прошивка") & semantic.concepts_of("микроконтроллер"))

    def test_semantic_rank_orders_by_relevance(self):
        rows = [
            {"content": "Предпочитаю тёмную тему оформления"},
            {"content": "ESP32 подключён к Home Assistant"},
            {"content": "Люблю чай по утрам"},
        ]
        ranked = semantic.semantic_rank("как подключить ESP32 к умному дому?", rows)
        self.assertTrue(ranked)
        self.assertIn("ESP32", ranked[0][1]["content"])


class SemanticMemoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = Database(Path(self.tmp.name) / "semantic.db")

    def tearDown(self):
        self.tmp.cleanup()

    def test_memory_context_matches_by_meaning(self):
        rows = [
            {"category": "Техника", "content": "Ноутбук с SSD на 1 ТБ", "source": "explicit",
             "updated_at": "2026-01-01T00:00:00"},
            {"category": "Предпочтения", "content": "Люблю зелёный чай", "source": "explicit",
             "updated_at": "2026-01-01T00:00:00"},
        ]
        ctx = memory.memory_context(rows, "какой у меня компьютер и диск?")
        self.assertIn("Ноутбук с SSD", ctx)
        self.assertNotIn("зелёный чай", ctx)

    def test_history_context_ranks_by_relevance_not_recency(self):
        old = self.db.create_conversation()
        recent = self.db.create_conversation()
        self.db.save_message(old, "user", "Настраиваю ESP32 и MQTT на умном доме")
        self.db.save_message(recent, "assistant", "Сегодня хорошая погода и чай")
        ctx = memory.history_context(self.db, "как подключить ESP32 к MQTT?", exclude_conversation_id=recent)
        self.assertIn("ESP32", ctx)
        self.assertNotIn("чай", ctx)

    def test_memory_links_and_related_context(self):
        first = self.db.insert_memory_ignore("Проекты", "ESP32 подключён к Home Assistant", "explicit")
        self.db.insert_memory_ignore("Техника", "Микроконтроллер ESP32 с Wi-Fi", "explicit")
        self.db.insert_memory_ignore("Предпочтения", "Люблю чай с лимоном", "explicit")
        link_count = self.db.rebuild_memory_links()
        self.assertGreaterEqual(link_count, 2)

        rows = self.db.get_memory_rows()
        esp_row = next(r for r in rows if "Home Assistant" in r["content"])
        related = self.db.get_related_memory(esp_row["id"])
        self.assertTrue(any("Микроконтроллер" in r["content"] for r in related))
        self.assertFalse(any("чай" in r["content"] for r in related))
        ctx = memory.related_memory_context(self.db, [esp_row])
        self.assertIn("СВЯЗАННЫЕ ФАКТЫ", ctx)
        self.assertIn("Микроконтроллер", ctx)

    def test_auto_memory_semantic_dedup_and_links(self):
        self.db.insert_memory_ignore("Обо мне", "Меня зовут Миша", "explicit")
        added, refreshed = self.db.upsert_auto_memories([
            {"category": "Обо мне", "content": "меня зовут, миша!"},
        ])
        self.assertEqual((added, refreshed), (0, 1))
        self.assertEqual(len(self.db.get_memory_rows()), 1)

    def test_auto_memory_filter_rejects_noise_and_secrets(self):
        raw = json.dumps({"memories": [
            {"category": "Общее", "content": "API-ключ sk-1234567890"},
            {"category": "Общее", "content": "создай файл: note.txt"},
            {"category": "Общее", "content": "Как подключить ESP32?"},
            {"category": "Общее", "content": "Меня зовут Миша"},
        ]})
        result = ollama.parse_auto_memory_response(raw)
        self.assertEqual(result, [{"category": "Общее", "content": "Меня зовут Миша"}])


if __name__ == "__main__":
    unittest.main()
