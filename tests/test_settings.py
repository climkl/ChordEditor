"""Settings stay in native user storage across application updates."""

from pathlib import Path
import os
import sys
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from chord_editor.settings import create_settings


class NativeSettingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_packaged_app_uses_native_settings_across_updates(self):
        with tempfile.TemporaryDirectory() as folder:
            filenames = []
            for version in ("old", "updated"):
                root = Path(folder) / version
                root.mkdir()
                executable = str(root / "ChordEditor.exe")
                with patch.object(sys, "frozen", True, create=True), \
                        patch.object(sys, "executable", executable), \
                        patch.object(sys, "argv", [executable]):
                    settings = create_settings()
                    self.assertEqual(settings.format(), QSettings.Format.NativeFormat)
                    filenames.append(settings.fileName())
                    self.assertFalse((root / "ChordEditor.ini").exists())
            self.assertEqual(filenames[0], filenames[1])
            if sys.platform == "win32":
                self.assertIn("HKEY_CURRENT_USER", filenames[0])

    def test_old_portable_file_and_flag_do_not_enable_portable_storage(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            ini = root / "ChordEditor.ini"
            ini.write_text("[broken", encoding="utf-8")
            with patch.object(sys, "frozen", True, create=True), \
                    patch.object(sys, "executable", str(root / "ChordEditor.exe")), \
                    patch.object(sys, "argv", ["chord-editor", "--portable"]):
                self.assertEqual(create_settings().format(), QSettings.Format.NativeFormat)
            self.assertEqual(ini.read_text(encoding="utf-8"), "[broken")
