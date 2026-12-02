"""Appearance changes must preserve independent editor sessions."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings, QSize
from PySide6.QtGui import QIcon, QPalette
from PySide6.QtWidgets import QApplication

from chord_editor.services import chordpro
from chord_editor.ui.icons import toolbar_icon
from chord_editor.ui.main_window import MainWindow
from chord_editor.ui.theme import apply_theme


class ThemeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.settings = QSettings(str(Path(folder.name) / "settings.ini"), QSettings.Format.IniFormat)
        self.settings.setValue("recent_files", [])
        self.window = self.make_window()

    def make_window(self):
        with patch("chord_editor.ui.main_window.create_settings", return_value=self.settings):
            return MainWindow()

    def tearDown(self):
        for session in self.window.sessions():
            session.dirty = False
        self.window.close()
        self.window.deleteLater()
        apply_theme(self.app, False)

    def test_icon_toggle_applies_immediately_and_persists_both_modes(self):
        self.window.show()
        self.app.processEvents()
        self.assertFalse(self.window.theme_button.isChecked())
        light_background = self.app.palette().color(QPalette.ColorRole.Window)
        self.window.theme_button.click()
        self.app.processEvents()
        self.assertTrue(self.window.theme_button.isChecked())
        self.assertEqual(self.window.theme_button.accessibleName(), "Switch to light mode")
        self.assertLess(self.app.palette().color(QPalette.ColorRole.Window).lightness(), light_background.lightness())
        self.assertLess(self.window.start_page.palette().color(QPalette.ColorRole.Window).lightness(), 60)
        palette = self.app.palette()
        self.assertGreater(palette.color(QPalette.ColorRole.ToolTipText).lightness(),
                           palette.color(QPalette.ColorRole.ToolTipBase).lightness() + 100)
        other = self.make_window()
        try:
            self.assertTrue(other.theme_button.isChecked())
            other.theme_button.click()
            self.assertFalse(self.settings.value("appearance/darkMode", type=bool))
            self.assertEqual(other.theme_button.toolTip(), "Switch to dark mode")
        finally:
            other.close()
            other.deleteLater()
        reopened = self.make_window()
        try:
            self.assertFalse(reopened.theme_button.isChecked())
        finally:
            reopened.close()
            reopened.deleteLater()

    def test_toggle_preserves_song_anchors_history_and_malformed_source(self):
        first = self.window.load_document("[C][G]Glo[D]ria")
        second = self.window.load_document("[Am]Other song")
        second.source_toggle.click()
        second.source.setPlainText("[unfinished")
        source = second.source.toPlainText()
        first_song = chordpro.dumps(first.song)
        history = list(first.history)
        self.window.theme_button.click()
        self.assertIs(self.window.active_session(), second)
        self.assertEqual(second.source.toPlainText(), source)
        self.assertTrue(second.dirty)
        self.assertEqual(chordpro.dumps(first.song), first_song)
        self.assertEqual(first.history, history)
        self.assertFalse(first.dirty)
        self.window.return_to_start()
        self.window.theme_button.click()
        self.assertEqual(len(self.window.sessions()), 2)
        self.assertEqual(second.source.toPlainText(), source)

    def test_existing_toolbar_icons_repaint_with_new_theme_and_disabled_state(self):
        icon = toolbar_icon("home")
        size = QSize(48, 48)
        light = icon.pixmap(size).toImage()
        self.window.theme_button.click()
        dark = icon.pixmap(size).toImage()
        self.assertNotEqual(light, dark)
        disabled = icon.pixmap(size, QIcon.Mode.Disabled).toImage()
        self.assertNotEqual(dark, disabled)
