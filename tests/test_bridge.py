"""Проверки локального моста myai.bridge для нового Tauri-интерфейса."""

import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from myai.bridge.server import activity_series, build_dashboard, relative_time
from myai.core.database import Database


class BridgeDashboardTests(unittest.TestCase):
    def test_dashboard_payload_shape(self):
        data = build_dashboard()
        for key in ("ollama", "database", "memory", "activity", "recent", "system"):
            self.assertIn(key, data)

        self.assertIsInstance(data["ollama"]["ok"], bool)
        self.assertTrue(data["ollama"]["model"])
        self.assertIsInstance(data["ollama"]["models"], list)
        self.assertIsInstance(data["database"]["ok"], bool)
        self.assertGreaterEqual(data["database"]["conversations"], 0)
        self.assertGreaterEqual(data["database"]["messages"], 0)
        self.assertGreaterEqual(data["memory"]["count"], 0)

        self.assertEqual(len(data["activity"]), 7)
        for day in data["activity"]:
            self.assertIn("date", day)
            self.assertIn("label", day)
            self.assertGreaterEqual(day["count"], 0)

        sys = data["system"]
        for key in ("cpu", "ram", "ram_used_gb", "ram_total_gb", "gpu", "disks"):
            self.assertIn(key, sys)
        self.assertIsInstance(sys["disks"], dict)

    def test_activity_series_counts(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Database(Path(tmp) / "test_bridge.db")
            series = activity_series(db, days=7)
        self.assertEqual(len(series), 7)
        self.assertTrue(all(item["count"] == 0 for item in series))
        self.assertEqual(len({item["label"] for item in series}), 7)

    def test_relative_time(self):
        now = datetime.now()
        self.assertEqual(relative_time(now.isoformat(timespec="seconds")), "только что")
        self.assertIn("мин", relative_time((now - timedelta(minutes=5)).isoformat(timespec="seconds")))
        self.assertIn("ч.", relative_time((now - timedelta(hours=3)).isoformat(timespec="seconds")))
        self.assertIn("дн.", relative_time((now - timedelta(days=2)).isoformat(timespec="seconds")))
        self.assertEqual(relative_time("не дата"), "")


if __name__ == "__main__":
    unittest.main()
