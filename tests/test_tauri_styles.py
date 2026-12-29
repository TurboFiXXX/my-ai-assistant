"""Проверки читаемости нативных элементов Tauri-интерфейса при светлой теме Windows."""

import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STYLES = ROOT / "desktop" / "src" / "styles.css"


class TauriNativeSelectTests(unittest.TestCase):
    def test_native_select_uses_dark_scheme_on_light_windows_theme(self):
        css = STYLES.read_text(encoding="utf-8")
        self.assertIn("color-scheme: dark;", css)
        self.assertIn("html[data-env=\"warm\"]", css)
        self.assertIn("select option", css)
        # Нативный popup option должен иметь тёмный фон и светлый текст,
        # иначе при системной светлой теме пункты становятся нечитаемыми.
        self.assertIn("background-color: #242b38;", css)
        self.assertIn("color: #f5f8ff;", css)
        self.assertIn("select option:checked", css)


if __name__ == "__main__":
    unittest.main()
