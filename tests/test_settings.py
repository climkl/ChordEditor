"""Portable preferences and recent songs survive moving the application folder."""

from pathlib import Path
import os
import shutil
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings
from PySide6.QtWidgets import QApplication

from chord_editor.settings import (
    app_directory, create_settings, portable_directory,
    recent_file_path, stored_recent_path,
)


class PortableSettingsTests(unittest.TestCase):
    def test_portable_home_opens_and_removes_relative_sample_recent(self):
        from chord_editor.ui.main_window import MainWindow
        from chord_editor.ui.theme import apply_theme

        app = QApplication.instance() or QApplication([])
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "ChordEditor.ini").write_text("[portable]\nversion=1\n", encoding="utf-8")
            with patch("chord_editor.settings.app_directory", return_value=root), \
                    patch("chord_editor.settings.sys.argv", ["chord-editor"]):
                window = MainWindow()
                try:
                    recent = window.start_page.recent_list.item(0)
                    self.assertIsNotNone(recent)
                    paths = window.settings.value("recent_files", type=list)
                    self.assertTrue(all(not Path(path).is_absolute() for path in paths))
                    self.assertTrue(all((root / path).is_file() for path in paths))
                    self.assertEqual((root / paths[0]).parent, root / "ChordEditor-data" / "samples")
                    window.start_page.recent_list.itemClicked.emit(recent)
                    self.assertEqual(window.active_session().path, root / paths[0])
                    window.remember(root / paths[0])
                    self.assertEqual(window.settings.value("recent_files", type=list).count(paths[0]), 1)
                    window.remove_recent(str(root / paths[0]))
                    self.assertNotIn(paths[0], window.settings.value("recent_files", type=list))
                    self.assertTrue((root / paths[0]).is_file())
                finally:
                    window.close()
                    window.deleteLater()
                    apply_theme(app, False)

    def test_frozen_app_uses_executable_folder_not_extraction_folder(self):
        with patch("chord_editor.settings.sys.frozen", True, create=True), \
                patch("chord_editor.settings.sys.executable", str(Path.cwd() / "dist" / "ChordEditor.exe")):
            self.assertEqual(app_directory(), Path.cwd() / "dist")

    def test_double_click_executable_creates_portable_ini_without_flags(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder).resolve()
            executable = str(root / "ChordEditor.exe")
            with patch("chord_editor.settings.sys.frozen", True, create=True), \
                    patch("chord_editor.settings.sys.executable", executable), \
                    patch("chord_editor.settings.sys.argv", [executable]):
                self.assertEqual(portable_directory(), root)
                settings = create_settings()
                self.assertEqual(settings.format(), QSettings.Format.IniFormat)
                self.assertEqual(Path(settings.fileName()), root / "ChordEditor.ini")
                self.assertTrue((root / "ChordEditor.ini").is_file())

    def test_native_launch_keeps_native_settings(self):
        with tempfile.TemporaryDirectory() as folder, \
                patch("chord_editor.settings.app_directory", return_value=Path(folder)), \
                patch("chord_editor.settings.sys.argv", ["chord-editor"]):
            self.assertIsNone(portable_directory())
            self.assertEqual(create_settings().format(), QSettings.Format.NativeFormat)

    def test_migration_restart_and_relocation(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            original = root / "original"
            original.mkdir()
            native = QSettings(str(root / "native.ini"), QSettings.Format.IniFormat)
            native.setValue("appearance/darkMode", True)
            native.setValue("recent_files", [])
            constructor = QSettings
            with patch("chord_editor.settings.app_directory", return_value=original), \
                    patch("chord_editor.settings.sys.argv", ["chord-editor", "--portable"]), \
                    patch("chord_editor.settings.QSettings", wraps=constructor) as factory:
                factory.side_effect = lambda *args: constructor(*args) if args else native
                factory.Format = constructor.Format
                factory.Status = constructor.Status
                settings = create_settings()
                self.assertTrue(settings.value("appearance/darkMode", type=bool))
                self.assertTrue(settings.contains("recent_files"))
                song = original / "songs" / "example.cho"
                song.parent.mkdir()
                song.write_text("[C]Hello", encoding="utf-8")
                settings.setValue("recent_files", [stored_recent_path(song)])
                settings.setValue("appearance/darkMode", False)
                settings.sync()
                self.assertTrue(native.value("appearance/darkMode", type=bool))
                external = root / "external.cho"
                self.assertEqual(Path(stored_recent_path(external)), external)
            moved = root / "moved"
            shutil.move(str(original), str(moved))
            with patch("chord_editor.settings.app_directory", return_value=moved), \
                    patch("chord_editor.settings.sys.argv", ["chord-editor"]):
                self.assertEqual(portable_directory(), moved)
                restored = create_settings()
                self.assertFalse(restored.value("appearance/darkMode", type=bool))
                recents = restored.value("recent_files", type=list)
                resolved = Path(recent_file_path(recents[0]))
                self.assertEqual(resolved, moved / "songs" / "example.cho")
                self.assertEqual(resolved.read_text(encoding="utf-8"), "[C]Hello")

    def test_invalid_ini_reports_error_instead_of_using_native_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "ChordEditor.ini").write_text("[broken", encoding="utf-8")
            with patch("chord_editor.settings.app_directory", return_value=root), \
                    patch("chord_editor.settings.sys.argv", ["chord-editor"]):
                with self.assertRaises(OSError):
                    create_settings()
