"""Document isolation and unsaved-change handling across song tabs."""

import os
from pathlib import Path
import tempfile
import time
import unittest
from unittest.mock import patch
from zipfile import ZipFile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QMimeData, QPoint, QPointF, QSettings, Qt, QUrl
from PySide6.QtGui import QCloseEvent, QDragEnterEvent, QDragLeaveEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox, QToolButton, QWidget

from chord_editor.services import chordpro
from chord_editor.domain.document import LyricLine
from chord_editor.domain.preferences import set_preference
from chord_editor.ui.fonts import selected_font
from chord_editor.ui.print_layout import ExportOptions
from chord_editor.ui.main_window import MainWindow
from chord_editor.ui.lyric_line import LyricLineWidget


class WorkspaceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setOrganizationName("ChordEditorTests")
        cls.app.setApplicationName("ChordEditorTests")

    def setUp(self):
        self.settings_folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.settings_folder.cleanup)
        settings = QSettings(str(Path(self.settings_folder.name) / "settings.ini"),
                             QSettings.Format.IniFormat)
        location = patch("chord_editor.ui.main_window.QStandardPaths.writableLocation",
                         return_value=self.settings_folder.name)
        location.start()
        self.addCleanup(location.stop)
        with patch("chord_editor.ui.main_window.create_settings", return_value=settings):
            self.window = MainWindow()

    def tearDown(self):
        for session in self.window.sessions():
            session.dirty = False
        self.window.close()
        self.window.deleteLater()

    def test_startup_shows_home_without_a_document(self):
        self.assertIs(self.window.pages.currentWidget(), self.window.start_page)
        self.assertEqual(self.window.session_tabs.count(), 0)
        self.assertTrue(self.window.home_button.isChecked())
        from chord_editor import __version__
        from PySide6.QtWidgets import QStatusBar
        self.assertIsNone(self.window.start_page.findChild(QWidget, "appVersion"))
        self.window.about_button.click()
        self.assertEqual(self.window.about_dialog.version_label.text(), f"Version {__version__}")
        self.window.about_dialog.close()
        self.assertFalse(self.window.findChildren(QStatusBar))

    def test_empty_navigation_double_click_toggles_fullscreen(self):
        self.window.show()
        self.app.processEvents()
        navigation = self.window.findChild(QWidget, 'workspaceNavigation')
        QTest.mouseDClick(navigation, Qt.MouseButton.LeftButton, pos=QPoint(2, 2))
        self.assertTrue(self.window.isFullScreen())
        QTest.mouseDClick(navigation, Qt.MouseButton.LeftButton, pos=QPoint(2, 2))
        self.assertFalse(self.window.isFullScreen())

    def test_empty_tab_space_toggles_but_song_tab_does_not(self):
        session = self.window.load_document('[C]Hello')
        self.window.show()
        self.app.processEvents()
        tabs = self.window.session_tabs
        QTest.mouseDClick(tabs, Qt.MouseButton.LeftButton, pos=tabs.tabRect(0).center())
        self.assertFalse(self.window.isFullScreen())
        QTest.mouseDClick(tabs, Qt.MouseButton.LeftButton,
                         pos=QPoint(tabs.width() - 2, tabs.height() // 2))
        self.assertTrue(self.window.isFullScreen())
        self.assertIs(self.window.active_session(), session)
        self.assertFalse(session.dirty)

    def test_fullscreen_shortcuts_restore_maximized_window(self):
        self.window.showMaximized()
        self.window.activateWindow()
        self.app.processEvents()
        QTest.keyClick(self.window, Qt.Key.Key_F11)
        self.assertTrue(self.window.isFullScreen())
        QTest.keyClick(self.window, Qt.Key.Key_F11)
        self.assertFalse(self.window.isFullScreen())
        self.assertTrue(self.window.isMaximized())
        QTest.keyClick(self.window, Qt.Key.Key_F11)
        QTest.keyClick(self.window, Qt.Key.Key_Escape)
        self.assertFalse(self.window.isFullScreen())
        self.assertTrue(self.window.isMaximized())

    def test_landing_buttons_show_distinct_pickers_and_cancel_leaves_home(self):
        with patch.object(QFileDialog, "getOpenFileName", return_value=("", "")) as picker:
            self.window.start_page.open_button.click()
            self.assertIn("ChordPro", picker.call_args.args[1])
            self.window.start_page.import_button.click()
            self.assertIn("*.docx", picker.call_args.args[3])
            self.assertIn("*.pdf", picker.call_args.args[3])
        self.assertIsNone(self.window.active_session())
        self.assertEqual(self.window.session_tabs.count(), 0)

    def test_new_song_defaults_to_noto_sans_and_light_and_keeps_them_after_save(self):
        first = self.window.new_song()
        self.assertEqual(first.toolbar.font_selector.currentText(), "Noto Sans")
        self.assertEqual(ExportOptions.for_song(first.song).text_weight, "light")
        self.assertTrue(first.dirty)
        original = chordpro.dumps(first.song)
        self.window.return_to_start()
        second = self.window.new_song()
        self.assertEqual(chordpro.dumps(first.song), original)
        self.assertIsNot(first.song, second.song)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "new.cho"
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "")):
                self.assertTrue(first.save_song())
            self.assertTrue(self.window.close_session(0))
            reopened = self.window.open_song(path=path)
            self.assertEqual(selected_font(reopened.song), "Noto Sans")
            self.assertEqual(ExportOptions.for_song(reopened.song).text_weight, "light")
            self.assertFalse(reopened.dirty)

    def drop_files(self, button, urls):
        mime = QMimeData()
        mime.setUrls(urls)
        enter = QDragEnterEvent(QPoint(10, 10), Qt.DropAction.CopyAction,
                                mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        QApplication.sendEvent(button, enter)
        drop = QDropEvent(QPointF(10, 10), Qt.DropAction.CopyAction,
                          mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        if enter.isAccepted():
            self.assertTrue(button.property("fileDragActive"))
            QApplication.sendEvent(button, drop)
            self.assertFalse(button.property("fileDragActive"))
        return enter.isAccepted(), drop.isAccepted()

    def test_home_file_drops_open_and_import_without_changing_dirty_session(self):
        first = self.window.new_song()
        before = chordpro.dumps(first.song)
        self.window.return_to_start()
        page = self.window.start_page
        with tempfile.TemporaryDirectory() as folder:
            song = Path(folder) / "song.CHO"
            song.write_text("{title: Dropped song}\n[C]Hello", encoding="utf-8")
            text = Path(folder) / "lyrics.txt"
            text.write_text("Sing together", encoding="utf-8")
            with patch.object(QFileDialog, "getOpenFileName") as picker:
                self.assertEqual(self.drop_files(page.open_button, [QUrl.fromLocalFile(str(song))]), (True, True))
                opened = self.window.active_session()
                self.assertEqual(opened.path, song.resolve())
                self.assertFalse(opened.dirty)
                self.window.return_to_start()
                self.assertEqual(self.drop_files(page.import_button, [QUrl.fromLocalFile(str(text))]), (True, True))
                imported = self.window.active_session()
                self.assertIsNone(imported.path)
                self.assertTrue(imported.dirty)
                self.assertIn("Sing together", chordpro.dumps(imported.song))
                self.window.return_to_start()
                self.drop_files(page.open_button, [QUrl.fromLocalFile(str(song))])
                self.assertIs(self.window.active_session(), opened)
                picker.assert_not_called()
            self.assertEqual(len(self.window.sessions()), 3)
            self.assertTrue(first.dirty)
            self.assertEqual(chordpro.dumps(first.song), before)

    def test_home_file_drops_reject_wrong_types_remote_urls_and_multiple_files(self):
        page = self.window.start_page
        with tempfile.TemporaryDirectory() as folder:
            song = Path(folder) / "song.cho"
            song.write_text("[C]Hello", encoding="utf-8")
            text = Path(folder) / "lyrics.txt"
            text.write_text("Hello", encoding="utf-8")
            song_url, text_url = (QUrl.fromLocalFile(str(path)) for path in (song, text))
            for button, urls in (
                (page.open_button, [text_url]),
                (page.import_button, [song_url]),
                (page.open_button, [song_url, song_url]),
                (page.open_button, [QUrl("https://example.com/song.cho")]),
                (page.open_button, [QUrl.fromLocalFile(str(Path(folder) / "missing.cho"))]),
                (page.open_button, [QUrl.fromLocalFile(folder)]),
            ):
                with self.subTest(urls=urls):
                    self.assertEqual(self.drop_files(button, urls), (False, False))
            self.assertEqual(len(self.window.sessions()), 0)

    def test_home_import_drop_accepts_all_document_extensions_and_clears_highlight(self):
        button = self.window.start_page.import_button
        with tempfile.TemporaryDirectory() as folder:
            for extension in (".PDF", ".txt", ".docx"):
                path = Path(folder) / ("document" + extension)
                path.touch()
                with patch.object(self.window, "import_text") as importer:
                    self.assertEqual(self.drop_files(button, [QUrl.fromLocalFile(str(path))]), (True, True))
                    importer.assert_called_once_with(path=path)
            mime = QMimeData()
            mime.setUrls([QUrl.fromLocalFile(str(path))])
            enter = QDragEnterEvent(QPoint(10, 10), Qt.DropAction.CopyAction,
                                    mime, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
            QApplication.sendEvent(button, enter)
            self.assertTrue(button.property("fileDragActive"))
            QApplication.sendEvent(button, QDragLeaveEvent())
            self.assertFalse(button.property("fileDragActive"))

    def test_new_song_defaults_do_not_change_opened_song_preferences(self):
        sources = ["[C]Existing song"]
        configured = chordpro.loads("[G]Configured song")
        set_preference(configured, "font", "Lato")
        set_preference(configured, "export", {"text_weight": "regular"})
        sources.append(chordpro.dumps(configured))
        with tempfile.TemporaryDirectory() as folder:
            for index, source in enumerate(sources):
                path = Path(folder) / f"existing-{index}.cho"
                path.write_text(source, encoding="utf-8")
                existing = self.window.open_song(path=path)
                before = chordpro.dumps(existing.song)
                self.window.new_song()
                self.assertEqual(chordpro.dumps(existing.song), before)
                self.assertEqual(selected_font(existing.song), "System default" if index == 0 else "Lato")
                self.assertEqual(ExportOptions.for_song(existing.song).text_weight, "regular")
                self.assertFalse(existing.dirty)

    def test_pdf_import_can_be_edited_undone_saved_and_closed_independently(self):
        from chord_editor.domain.document import Chord, LyricLine
        from chord_editor.ui.print_layout import ExportOptions, PrintLayout

        first = self.window.new_song()
        before = chordpro.dumps(first.song)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "original.PDF"
            PrintLayout(chordpro.loads("{title: Original morning}\n{key: G}\n{comment: Verse 1}\n[G]Sing [D]together\n[C]Watch the river [G]flow"),
                        ExportOptions()).export_pdf(path)
            original = path.read_bytes()
            second = self.window.import_text(path=path)
            self.assertIsNotNone(second)
            self.assertEqual(self.window.session_tabs.count(), 2)
            self.assertIs(self.window.active_session(), second)
            self.assertIsNone(second.path)
            self.assertTrue(second.dirty)
            self.assertIn('Review chord positions', second.toast.text())
            self.assertEqual(selected_font(second.song), "Noto Sans")
            self.assertEqual(ExportOptions.for_song(second.song).text_weight, "light")
            self.assertEqual(chordpro.dumps(first.song), before)
            self.assertTrue(first.dirty)
            line = next(line for line in second.song.lines if isinstance(line, LyricLine) and line.text == 'Sing together')
            self.assertEqual(line.chords, [Chord(0, 'G'), Chord(5, 'D')])
            # PDF fonts can encode 'fl' as one ligature glyph. Imported lyrics
            # must be ordinary editable text with the corresponding offsets.
            flow = next(line for line in second.song.lines if isinstance(line, LyricLine) and line.text == 'Watch the river flow')
            self.assertEqual(flow.chords, [Chord(0, 'C'), Chord(16, 'G')])
            line.replace_text('We ' + line.text)
            second.visual_changed()
            self.assertEqual(line.chords, [Chord(3, 'G'), Chord(8, 'D')])
            second.undo()
            restored = chordpro.dumps(second.song)
            self.assertIn('[G]Sing [D]together', restored)
            # Home retains this imported tab and the other dirty song.
            self.window.return_to_start()
            self.assertEqual(len(self.window.sessions()), 2)
            self.window.activate_session(1)
            with patch.object(QMessageBox, 'question', return_value=QMessageBox.StandardButton.Cancel):
                self.assertFalse(self.window.close_session(1))
            destination = Path(folder) / 'edited.cho'
            with patch.object(QFileDialog, 'getSaveFileName', return_value=('', '')):
                self.assertFalse(second.save_song())
            self.assertTrue(second.dirty)
            with patch.object(QFileDialog, 'getSaveFileName', return_value=(str(destination), '')), \
                 patch.object(self.window, 'remember'):
                self.assertTrue(second.save_song())
            self.assertEqual(destination.read_text(encoding='utf-8'), restored)
            self.assertEqual(path.read_bytes(), original)
            self.assertTrue(self.window.close_session(1))
            self.assertIs(self.window.active_session(), first)
            self.assertEqual(chordpro.dumps(first.song), before)

    def test_failed_pdf_import_does_not_create_or_modify_sessions(self):
        first = self.window.new_song()
        before = chordpro.dumps(first.song)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'broken.pdf'
            path.write_bytes(b'not a PDF')
            with patch.object(QMessageBox, 'warning') as warning:
                self.assertIsNone(self.window.import_text(path=path))
            warning.assert_called_once()
            self.assertIn('could not be read', warning.call_args.args[2])
        self.assertEqual(self.window.sessions(), [first])
        self.assertIs(self.window.active_session(), first)
        self.assertEqual(chordpro.dumps(first.song), before)

    def test_home_preserves_incomplete_source_and_returns_to_same_tab(self):
        session = self.window.load_document("[G]Sing")
        session.source_toggle.click()
        session.source.setPlainText("[Cm")
        with patch.object(QMessageBox, "question") as prompt:
            self.window.home_button.click()
        prompt.assert_not_called()
        self.assertIsNone(self.window.active_session())
        self.window.session_tabs.tabBarClicked.emit(0)
        self.assertIs(self.window.active_session(), session)
        self.assertEqual(session.source.toPlainText(), "[Cm")
        self.assertTrue(session.source_toggle.isChecked())
        self.assertTrue(session.dirty)

    def test_refresh_marks_missing_paths_without_removing_history_and_recovers(self):
        with tempfile.TemporaryDirectory() as folder:
            available = Path(folder) / "available.cho"
            missing = Path(folder) / "missing.cho"
            available.touch()
            paths = [str(available), str(missing)]
            settings = self.window.settings
            settings.setValue("recent_files", paths)
            home = self.window.start_page

            home.refresh_button.click()

            self.assertEqual([home.recent_list.item(i).data(Qt.ItemDataRole.UserRole)
                              for i in range(home.recent_list.count())], paths)
            saved = QSettings(settings.fileName(), QSettings.Format.IniFormat)
            self.assertEqual(saved.value("recent_files", [], type=list), paths)
            missing_item = home.recent_list.item(1)
            self.assertIn("missing", missing_item.text())
            self.assertEqual(missing_item.foreground().color().name(), "#b42318")
            self.assertIn("File not found", missing_item.toolTip())
            self.assertIn(str(missing), missing_item.toolTip())
            self.assertFalse(home.refresh_button.icon().isNull())
            self.assertEqual(home.refresh_button.text(), "")
            self.assertIn("recheck", home.refresh_button.toolTip())
            self.assertEqual(self.window.session_tabs.count(), 0)

            missing.touch()
            home.refresh_button.click()
            self.assertEqual(home.recent_list.item(1).text(), missing.name)
            self.assertNotIn("File not found", home.recent_list.item(1).toolTip())
            self.assertNotEqual(home.recent_list.item(1).foreground().color().name(), "#b42318")
            self.assertEqual(settings.value("recent_files", [], type=list), paths)

    def test_minus_removes_recent_without_opening_deleting_or_closing_song(self):
        paths = self.window.settings.value("recent_files", [], type=list)
        filename = paths[0]
        original = Path(filename).read_bytes()
        session = self.window.open_song(path=Path(filename))
        self.window.return_to_start()
        self.window.show()
        self.app.processEvents()
        QTest.qWait(self.app.doubleClickInterval() + 30)
        home = self.window.start_page
        item = home.recent_list.item(0)
        row = home.recent_list.itemWidget(item)
        QTest.mouseMove(row, QPoint(20, row.height() // 2))
        button = row.findChild(QToolButton, "removeRecent")
        self.assertFalse(button.icon().isNull())
        with patch.object(self.window, "open_song") as open_song:
            QTest.mouseClick(button, Qt.MouseButton.LeftButton)
            open_song.assert_not_called()
        self.assertEqual(Path(filename).read_bytes(), original)
        self.assertIn(session, self.window.sessions())
        self.assertIsNone(self.window.active_session())
        expected = [path for path in paths if path != filename]
        self.assertEqual(self.window.settings.value("recent_files", [], type=list), expected)
        saved = QSettings(self.window.settings.fileName(), QSettings.Format.IniFormat)
        self.assertEqual(saved.value("recent_files", [], type=list), expected)
        self.assertEqual(home.recent_list.count(), len(expected))
        if not expected:
            self.assertTrue(home.recent_list.isHidden())
        self.window.initialize_recents()
        self.assertEqual(self.window.settings.value("recent_files", [], type=list), expected)

    def test_recent_row_click_opens_song_and_missing_entry_can_be_removed(self):
        self.window.show()
        self.app.processEvents()
        home = self.window.start_page
        row = home.recent_list.itemWidget(home.recent_list.item(0))
        QTest.mouseClick(row, Qt.MouseButton.LeftButton,
                         pos=QPoint(20, row.height() // 2))
        self.assertEqual(self.window.session_tabs.count(), 1)
        self.window.return_to_start()
        QTest.qWait(self.app.doubleClickInterval() + 30)
        self.window.settings.setValue("recent_files", ["missing.cho", "other.cho"])
        self.window.refresh_recents()
        row = home.recent_list.itemWidget(home.recent_list.item(0))
        QTest.mouseMove(row, QPoint(20, row.height() // 2))
        button = row.findChild(QToolButton, "removeRecent")
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.assertEqual(self.window.settings.value("recent_files", [], type=list), ["other.cho"])
        self.assertEqual(self.window.session_tabs.count(), 1)

    def test_startup_keeps_missing_recent_entries(self):
        paths = ["unavailable-song.cho"]
        self.window.settings.setValue("recent_files", paths)
        with patch("chord_editor.ui.main_window.create_settings", return_value=self.window.settings):
            other = MainWindow()
        try:
            self.assertEqual(other.start_page.recent_list.count(), 1)
            self.assertEqual(other.settings.value("recent_files", [], type=list), paths)
            self.assertIn("File not found", other.start_page.recent_list.item(0).toolTip())
        finally:
            other.close()
            other.deleteLater()

    def test_new_user_recents_open_editable_sample_copies(self):
        from chord_editor.services.sample_songs import sample_directory

        sources = sorted(sample_directory().glob("*.cho"), key=lambda p: p.name.casefold())
        self.assertTrue(sources)
        paths = self.window.settings.value("recent_files", [], type=list)
        self.assertEqual([Path(p).name for p in paths], [p.name for p in sources])
        for source, filename in zip(sources, paths):
            # Windows temporary paths may use an 8.3 alias such as RUNNER~1.
            self.assertTrue(Path(filename).parent.samefile(
                Path(self.settings_folder.name) / "samples"))
            self.assertEqual(Path(filename).read_bytes(), source.read_bytes())
        self.window.start_page.recent_list.itemClicked.emit(
            self.window.start_page.recent_list.item(0))
        self.assertEqual(self.window.session_tabs.count(), 1)
        self.assertEqual(self.window.active_session().path, Path(paths[0]))
        self.assertFalse(self.window.active_session().dirty)

    def test_startup_preserves_explicitly_empty_recents(self):
        self.window.settings.setValue("recent_files", [])
        with patch("chord_editor.ui.main_window.create_settings", return_value=self.window.settings), \
                patch("chord_editor.ui.main_window.sample_songs.prepare_samples") as prepare:
            other = MainWindow()
        try:
            prepare.assert_not_called()
            self.assertEqual(other.start_page.recent_list.count(), 0)
        finally:
            other.close()
            other.deleteLater()

    def test_returning_home_clears_recent_file_selection_and_focus(self):
        home = self.window.start_page
        home.set_recent_files(["song.cho"])
        home.recent_list.setCurrentRow(0)
        self.window.load_document("[G]Song")
        self.window.home_button.click()
        self.assertEqual(home.recent_list.currentRow(), -1)
        self.assertFalse(home.recent_list.selectedItems())
        self.assertFalse(home.recent_list.hasFocus())

    def test_navigation_ignores_followup_clicks_until_short_delay_expires(self):
        self.window.show()
        self.window.activateWindow()
        session = self.window.load_document("[G]First")
        self.app.processEvents()
        source = session.source_toggle
        QTest.mouseClick(source, Qt.MouseButton.LeftButton)
        self.assertFalse(source.isChecked())
        QTest.qWait(self.app.doubleClickInterval() + 30)
        QTest.mouseClick(source, Qt.MouseButton.LeftButton)
        self.assertTrue(source.isChecked())
        self.window.home_button.click()
        count = self.window.session_tabs.count()
        QTest.mouseClick(self.window.start_page.new_button, Qt.MouseButton.LeftButton)
        self.assertEqual(self.window.session_tabs.count(), count)
        QTest.qWait(self.app.doubleClickInterval() + 30)
        QTest.mouseClick(self.window.start_page.new_button, Qt.MouseButton.LeftButton)
        self.assertEqual(self.window.session_tabs.count(), count + 1)

    def test_navigation_guard_expires_without_processing_timer_events(self):
        self.window.show()
        self.app.processEvents()
        session = self.window.load_document("[G]First")
        toggle = session.source_toggle
        with patch.object(QApplication, "doubleClickInterval", return_value=40):
            self.window.navigation_guard.start()
        QTest.mouseClick(toggle, Qt.MouseButton.LeftButton)
        self.assertFalse(toggle.isChecked())
        # Keep the GUI thread busy so no queued timeout can release the guard.
        time.sleep(0.06)
        QTest.mouseClick(toggle, Qt.MouseButton.LeftButton)
        self.assertTrue(toggle.isChecked())

    def test_recent_open_guards_clicks_after_slow_editor_layout(self):
        self.window.show()
        self.app.processEvents()
        home = self.window.start_page
        show_page = self.window.pages.setCurrentWidget

        def slow_show(page):
            show_page(page)
            # Layout must not consume the interval protecting the new page.
            QTest.qWait(self.app.doubleClickInterval() + 30)

        with patch.object(self.window.pages, "setCurrentWidget", side_effect=slow_show):
            row = home.recent_list.itemWidget(home.recent_list.item(0))
            QTest.mouseClick(row, Qt.MouseButton.LeftButton,
                             pos=QPoint(20, row.height() // 2))

        session = self.window.active_session()
        self.assertIsNotNone(session)
        before = chordpro.dumps(session.song)
        toggle = session.source_toggle
        QTest.mouseDClick(toggle, Qt.MouseButton.LeftButton)
        QTest.mouseRelease(toggle, Qt.MouseButton.LeftButton)
        QTest.mouseClick(toggle, Qt.MouseButton.LeftButton)
        self.assertFalse(toggle.isChecked())
        self.assertFalse(session.dirty)
        self.assertEqual(chordpro.dumps(session.song), before)

        QTest.qWait(self.app.doubleClickInterval() + 30)
        QTest.mouseClick(toggle, Qt.MouseButton.LeftButton)
        self.assertTrue(toggle.isChecked())

    def test_import_opens_new_tab_and_keeps_dirty_existing_song(self):
        first = self.window.load_document("[G]First")
        first.add_line()
        before = chordpro.dumps(first.song)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "lyrics.txt"
            path.write_text("Sing [loud]", encoding="utf-8")
            second = self.window.import_text(path=path)
            self.assertEqual(self.window.session_tabs.count(), 2)
            self.assertEqual(chordpro.dumps(first.song), before)
            self.assertTrue(first.dirty)
            self.assertIs(self.window.active_session(), second)
            self.assertIsNone(second.path)
            self.assertTrue(second.dirty)
            self.assertEqual(selected_font(second.song), "Noto Sans")
            self.assertEqual(ExportOptions.for_song(second.song).text_weight, "light")
            destination = Path(folder) / "song.cho"
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(destination), "")), \
                 patch.object(self.window, "remember"):
                self.assertTrue(second.save_song())
            self.assertEqual(path.read_text(encoding="utf-8"), "Sing [loud]")
            restored = chordpro.loads(destination.read_text(encoding="utf-8"))
            self.assertEqual([line.text for line in restored.lines if isinstance(line, LyricLine)], ["Sing [loud]"])
            self.assertEqual(selected_font(restored), "Noto Sans")
            self.assertEqual(ExportOptions.for_song(restored).text_weight, "light")

    def test_word_import_uses_new_song_font_and_weight_defaults(self):
        xml = '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body><w:p><w:r><w:t>Original lyrics</w:t></w:r></w:p></w:body></w:document>'
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "lyrics.DOCX"
            with ZipFile(path, "w") as archive:
                archive.writestr("word/document.xml", xml)
            original = path.read_bytes()
            session = self.window.import_text(path=path)
            self.assertEqual(selected_font(session.song), "Noto Sans")
            self.assertEqual(ExportOptions.for_song(session.song).text_weight, "light")
            self.assertIsNone(session.path)
            self.assertTrue(session.dirty)
            self.assertEqual(path.read_bytes(), original)

    def test_open_existing_file_activates_already_open_tab(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "song.cho"
            path.write_text("[G]Song", encoding="utf-8")
            with patch.object(self.window, "remember"):
                first = self.window.open_song(path=path)
                self.window.new_song()
                again = self.window.open_song(path=path)
            self.assertIs(first, again)
            self.assertEqual(self.window.session_tabs.count(), 2)
            self.assertIs(self.window.active_session(), first)

    def test_sessions_keep_separate_undo_and_view_state(self):
        first = self.window.load_document("[G]First")
        first.song.lines[0].replace_text("Edited first")
        first.visual_changed()
        first.source_toggle.click()
        second = self.window.load_document("[C]Second")
        second.add_line()
        second.undo()
        self.assertEqual(chordpro.dumps(second.song), "[C]Second")
        self.window.session_tabs.setCurrentIndex(0)
        self.assertTrue(first.source_toggle.isChecked())
        first.source_toggle.click()
        first.undo()
        self.assertEqual(chordpro.dumps(first.song), "[G]First")
        self.assertEqual(chordpro.dumps(second.song), "[C]Second")

    def test_close_button_targets_its_song_after_tabs_are_reordered(self):
        from PySide6.QtWidgets import QTabBar
        first = self.window.load_document("[G]First")
        second = self.window.load_document("[C]Second")
        close = self.window.session_tabs.tabButton(0, QTabBar.ButtonPosition.RightSide)
        self.window.session_tabs.moveTab(0, 1)
        close.click()
        self.assertEqual(self.window.sessions(), [second])
        self.assertNotIn(first, self.window.sessions())

    def test_cancel_closing_dirty_tab_keeps_it_open(self):
        first = self.window.new_song()
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Cancel):
            self.assertFalse(self.window.close_session(0))
        self.assertEqual(self.window.session_tabs.count(), 1)
        self.assertIs(self.window.active_session(), first)

    def test_discard_closing_last_tab_returns_home(self):
        self.window.new_song()
        with patch.object(QMessageBox, "question", return_value=QMessageBox.StandardButton.Discard):
            self.assertTrue(self.window.close_session(0))
        self.assertEqual(self.window.session_tabs.count(), 0)
        self.assertIsNone(self.window.active_session())
        self.assertTrue(self.window.home_button.isChecked())

    def test_close_prompts_for_each_dirty_song_and_cancel_keeps_all_tabs(self):
        self.window.new_song()
        self.window.new_song()
        event = QCloseEvent()
        with patch.object(QMessageBox, "question", side_effect=[QMessageBox.StandardButton.Discard,
                                                                 QMessageBox.StandardButton.Cancel]) as prompt:
            self.window.closeEvent(event)
        self.assertFalse(event.isAccepted())
        self.assertEqual(prompt.call_count, 2)
        self.assertEqual(self.window.session_tabs.count(), 2)

    def test_reordering_tabs_preserves_document_mapping(self):
        first = self.window.load_document("[G]First")
        second = self.window.load_document("[C]Second")
        self.window.session_tabs.moveTab(0, 1)
        self.window.activate_session(0)
        self.assertIs(self.window.active_session(), second)
        self.window.close_session(0)
        self.assertIs(self.window.active_session(), first)

    def test_failed_import_preserves_current_song(self):
        first = self.window.new_song()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "broken.docx"
            path.write_text("broken", encoding="utf-8")
            with patch.object(QMessageBox, "warning") as warning:
                self.window.import_text(path=path)
            warning.assert_called_once()
        self.assertIs(self.window.active_session(), first)
        self.assertEqual(self.window.session_tabs.count(), 1)

    def test_save_shortcut_targets_only_visible_session(self):
        with tempfile.TemporaryDirectory() as folder:
            first_path, second_path = Path(folder) / "first.cho", Path(folder) / "second.cho"
            first_path.write_text("First original", encoding="utf-8")
            second_path.write_text("Second original", encoding="utf-8")
            first = self.window.load_document("First edited", first_path)
            first.mark_dirty()
            second = self.window.load_document("Second edited", second_path)
            second.mark_dirty()
            self.window.show()
            self.window.activateWindow()
            editor = second.findChild(LyricLineWidget).editor
            editor.setFocus()
            self.app.processEvents()
            with patch.object(self.window, "remember"):
                QTest.keyClick(editor, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier)
            self.assertEqual(first_path.read_text(encoding="utf-8"), "First original")
            self.assertEqual(second_path.read_text(encoding="utf-8"), "Second edited")

    def test_save_and_undo_shortcuts_work_with_tab_bar_focus(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "song.cho"
            session = self.window.load_document("[G]Sing", path)
            session.song.lines[0].replace_text("Sing together")
            session.visual_changed()
            self.window.show()
            self.window.activateWindow()
            self.window.session_tabs.setFocus()
            self.app.processEvents()
            QTest.keyClick(self.window.session_tabs, Qt.Key.Key_S, Qt.KeyboardModifier.ControlModifier)
            self.assertEqual(path.read_text(encoding="utf-8"), "[G]Sing together")
            QTest.keyClick(self.window.session_tabs, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
            self.assertEqual(chordpro.dumps(session.song), "[G]Sing")

    def test_keyboard_undo_redo_after_chord_only_entry_stays_in_active_session(self):
        first = self.window.load_document('[F]Keep this song')
        first_before = chordpro.dumps(first.song)
        second = self.window.load_document('{comment: Intro}\n')
        self.window.show()
        self.window.activateWindow()
        QTest.qWait(self.app.doubleClickInterval() + 80)
        row = second.findChild(LyricLineWidget)
        for symbol in ('C', 'G/B'):
            row.lane.edit_chord(None)
            QTest.keyClicks(row.lane.inline_editor, symbol)
            QTest.keyClick(row.lane.inline_editor, Qt.Key.Key_Return)
        self.app.processEvents()
        self.assertIs(self.app.focusWidget(), row.lane)
        QTest.keyClick(self.app.focusWidget(), Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
        self.app.processEvents()
        self.assertEqual(chordpro.dumps(second.song), '{comment: Intro}\n[C]')
        # An untouched chord editor has no local redo; route to song redo.
        row = second.findChild(LyricLineWidget)
        row.lane.edit_chord(row.line.chords[0])
        QTest.keyClick(row.lane.inline_editor, Qt.Key.Key_Z,
                       Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
        self.app.processEvents()
        self.assertEqual(chordpro.dumps(second.song), '{comment: Intro}\n[C][G/B]')
        for _ in range(2):
            QTest.keyClick(self.app.focusWidget(), Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
            self.app.processEvents()
        self.assertEqual(chordpro.dumps(second.song), '{comment: Intro}\n')
        self.assertFalse(second.findChild(LyricLineWidget).editor.isHidden())
        self.assertEqual(chordpro.dumps(first.song), first_before)
        self.assertFalse(first.history)
