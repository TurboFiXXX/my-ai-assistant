"""Regression tests for theme-aware frosted surface depth."""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QGraphicsDropShadowEffect, QWidget

from myai.ui.message_card import MessageCard
from myai.ui.styles import apply_frosted_shadow, refresh_frosted_shadows


class FrostedSurfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_shadow_is_attached_and_refreshed_for_theme(self):
        widget = QWidget()
        apply_frosted_shadow(widget, "light", "soft")
        first = widget.graphicsEffect()
        self.assertIsInstance(first, QGraphicsDropShadowEffect)
        self.assertEqual(widget.property("frostedShadowStrength"), "soft")

        refresh_frosted_shadows(widget, "dark")
        second = widget.graphicsEffect()
        self.assertIsInstance(second, QGraphicsDropShadowEffect)
        self.assertEqual(second.color().alpha(), 82)
        widget.close()

    def test_user_message_bubble_has_theme_aware_shadow(self):
        card = MessageCard("user", "Привет", theme="light")
        effect = card.content_wrap.graphicsEffect()
        self.assertIsInstance(effect, QGraphicsDropShadowEffect)
        self.assertEqual(effect.color().alpha(), 34)

        card.apply_theme("dark")
        self.assertEqual(card.content_wrap.graphicsEffect().color().alpha(), 82)
        card.close()

    def test_assistant_message_uses_frosted_surface_and_theme_shadow(self):
        card = MessageCard("assistant", "Ответ", theme="dark")
        effect = card.content_wrap.graphicsEffect()
        self.assertIsInstance(effect, QGraphicsDropShadowEffect)
        self.assertEqual(effect.color().alpha(), 82)

        card.apply_theme("light")
        self.assertEqual(card.content_wrap.graphicsEffect().color().alpha(), 34)
        card.close()


if __name__ == "__main__":
    unittest.main()
