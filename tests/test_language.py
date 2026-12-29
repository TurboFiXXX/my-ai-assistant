"""Проверки локализации интерфейса (RU/EN) и настроек языка."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from myai import config


class LanguageSettingsTests(unittest.TestCase):
    def test_default_ru_and_save_en_ru(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "language_settings.json"
            with patch.object(config, "LANGUAGE_SETTINGS_PATH", path):
                self.assertEqual(config.load_language_setting(), "ru")
                self.assertEqual(config.save_language_setting("en"), "en")
                self.assertEqual(config.load_language_setting(), "en")
                self.assertEqual(json.loads(path.read_text(encoding="utf-8")), {"language": "en"})
                self.assertEqual(config.save_language_setting("invalid"), "ru")
                self.assertEqual(config.load_language_setting(), "ru")


if __name__ == "__main__":
    unittest.main()
