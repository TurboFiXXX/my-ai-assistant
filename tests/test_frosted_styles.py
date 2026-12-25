"""Regression tests for theme-aware frosted surface depth."""

import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication, QGraphicsDropShadowEffect, QWidget

from myai.ui.message_card import MessageCard
from myai.ui.styles import (
    apply_frosted_shadow, refresh_frosted_shadows, main_window_stylesheet,
    dialog_stylesheet, palette, UI_FONT_FAMILY, UI_FONT_POINT_SIZE,
)


class FrostedSurfaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_message_action_controls_have_consistent_interaction_states(self):
        for theme in ("light", "dark"):
            stylesheet = main_window_stylesheet(theme)
            self.assertIn("#header", stylesheet)
            self.assertIn("#welcomeContent", stylesheet)
            self.assertIn("#copyButton, #speakButton", stylesheet)
            self.assertIn("#copyButton:hover, #speakButton:hover", stylesheet)
            self.assertIn("#copyButton:pressed, #speakButton:pressed", stylesheet)
            self.assertIn("border-radius: 9px", stylesheet)

    def test_typography_matches_compact_chat_style_across_main_and_dialogs(self):
        for theme in ("light", "dark"):
            main = main_window_stylesheet(theme)
            dialog = dialog_stylesheet(theme)
            markdown = __import__("myai.ui.styles", fromlist=["markdown_stylesheet"]).markdown_stylesheet(theme)
            self.assertIn(UI_FONT_FAMILY, main)
            self.assertIn(UI_FONT_FAMILY, dialog)
            self.assertIn(UI_FONT_FAMILY, markdown)
            self.assertIn(f"font-size: {UI_FONT_POINT_SIZE}pt", main)
            self.assertIn(f"font-size: {UI_FONT_POINT_SIZE}pt", dialog)
            self.assertIn(f"font-size: {UI_FONT_POINT_SIZE}pt", markdown)
            self.assertIn("font-size: 16pt", dialog)
        self.assertEqual(UI_FONT_POINT_SIZE, 10.5)

    def test_semantic_status_colors_follow_both_themes(self):
        light = palette("light")
        dark = palette("dark")
        for key in ("success", "warning", "error", "neutral"):
            self.assertIn(key, light)
            self.assertIn(key, dark)
            self.assertNotEqual(light[key], dark[key])
        self.assertIn(light["success"], main_window_stylesheet("light"))
        self.assertIn(dark["success"], main_window_stylesheet("dark"))

    def test_dialog_theme_uses_shared_glass_surfaces_and_primary_actions(self):
        for theme in ("light", "dark"):
            stylesheet = dialog_stylesheet(theme)
            self.assertIn("QWidget#settingsPage", stylesheet)
            self.assertIn("QFrame#glassCard", stylesheet)
            self.assertIn('QPushButton[primary="true"]', stylesheet)
            self.assertIn('QDialogButtonBox QPushButton[primary="true"]', stylesheet)
            self.assertIn("QProgressBar::chunk", stylesheet)
            self.assertIn("QTableWidget::item:selected", stylesheet)
            self.assertIn("QTabWidget::pane", stylesheet)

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
