"""Optional song descriptions are literal, persistent, and session-local."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

from chord_editor.domain.document import Song, LyricLine
from chord_editor.domain.sections import section_blocks
from chord_editor.services import chordpro
from chord_editor.ui.main_window import MainWindow
from chord_editor.ui.song_description import SongDescription
from chord_editor.ui.print_layout import PrintLayout, ExportOptions


class DescriptionSourceTests(unittest.TestCase):
    def test_literal_multiline_description_round_trip_and_removal(self):
        text = 'Credits [C] {literal} \\ notes\n\nUnicode: 唱歌 & <b>plain</b>'
        song = Song([LyricLine('Sing', [])], description=text)
        restored = chordpro.loads(chordpro.dumps(song))
        self.assertEqual(restored, song)
        self.assertEqual(restored.description, text)
        self.assertEqual(len(section_blocks(restored)), 1)
        restored.description = ''
        self.assertNotIn('chordeditor_description', chordpro.dumps(restored))

    def test_malformed_or_duplicate_description_is_not_silently_discarded(self):
        for value in ['not-json', '12', 'null', '[]', '']:
            with self.subTest(value=value), self.assertRaises(chordpro.SourceError):
                chordpro.loads('{meta: chordeditor_description ' + value + '}')
        with self.assertRaises(chordpro.SourceError):
            chordpro.loads('{meta: chordeditor_description "one"}\n{meta: chordeditor_description "two"}')


class DescriptionUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setOrganizationName('ChordEditorTests')
        cls.app.setApplicationName('ChordEditorTests')

    def setUp(self):
        self.window = MainWindow()
        self.window.show()
        self.window.activateWindow()

    def tearDown(self):
        for session in self.window.sessions(): session.dirty = False
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def test_optional_field_keyboard_undo_redo_and_collapse(self):
        session = self.window.load_document('{title: Original}\n{comment: Verse}\n[C]Sing')
        QTest.qWait(self.app.doubleClickInterval() + 80)
        description = session.findChild(SongDescription)
        self.assertTrue(description.add_button.isVisible())
        self.assertTrue(description.editor.isHidden())
        description.add_button.click()
        QTest.keyClicks(description.editor, 'Plain [C] {notes}')
        self.assertEqual(session.song.description, 'Plain [C] {notes}')
        self.assertEqual(session.song.lines[-1].text, 'Sing')
        self.assertTrue(session.dirty)
        QTest.keyClick(description.editor, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
        self.app.processEvents()
        self.assertEqual(session.song.description, 'Plain [C] {notes')
        description = session.findChild(SongDescription)
        description.expand()
        QTest.keyClick(description.editor, Qt.Key.Key_Z,
                       Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(session.song.description, 'Plain [C] {notes}')
        description = session.findChild(SongDescription)
        description.editor.setFocus()
        description.editor.clear()
        description.editor.clearFocus()
        self.app.processEvents()
        self.assertEqual(session.song.description, '')
        self.assertTrue(description.editor.isHidden())
        self.assertTrue(description.add_button.isVisible())

    def test_description_save_source_navigation_and_session_isolation(self):
        first = self.window.load_document('{title: First}\n[C]Sing')
        first.findChild(SongDescription).editor.setPlainText('First credits\n[plain text]')
        second = self.window.load_document('{title: Second}\n[G]Again')
        self.assertEqual(second.song.description, '')
        second.findChild(SongDescription).editor.setPlainText('Second notes')
        self.window.return_to_start()
        self.window.activate_session(0)
        self.assertEqual(first.song.description, 'First credits\n[plain text]')
        first.source_toggle.click()
        self.assertIn('chordeditor_description', first.source.toPlainText())
        first.source_toggle.click()
        self.assertEqual(first.findChild(SongDescription).editor.toPlainText(), 'First credits\n[plain text]')
        with tempfile.TemporaryDirectory() as folder:
            destination = Path(folder) / 'first.cho'
            with patch.object(QFileDialog, 'getSaveFileName', return_value=(str(destination), '')), \
                 patch.object(self.window, 'remember'):
                self.assertTrue(first.save_song())
            self.assertEqual(chordpro.loads(destination.read_text(encoding='utf-8')), first.song)
        self.assertEqual(second.song.description, 'Second notes')
        with patch.object(QMessageBox, 'question', return_value=QMessageBox.StandardButton.Cancel):
            self.assertFalse(self.window.close_session(1))
        self.assertEqual(second.song.description, 'Second notes')

    def test_export_description_wraps_paginates_and_remains_in_lyrics_only(self):
        song = Song([LyricLine('Sing')], description=('Original notes [C] remain literal. ' * 10 + '\n') * 24)
        layout = PrintLayout(song, ExportOptions(include_chords=False))
        rows = [row for page in layout.pages for _, _, row in page if row.kind == 'meta']
        self.assertGreater(len(layout.pages), 1)
        self.assertEqual(''.join(row.text for row in rows), song.description.replace('\n', ''))
        self.assertTrue(all(not row.chords for row in rows))
        for page in layout.pages:
            for _, y, row in page:
                self.assertLessEqual(y + row.height, layout.bottom + .1)
