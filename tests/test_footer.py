"""Footers are plain text, session-local, and reserve space on exported pages."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pdfplumber
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog

from chord_editor.domain.document import Song, LyricLine
from chord_editor.services import chordpro, pdf_import
from chord_editor.ui.main_window import MainWindow
from chord_editor.ui.print_layout import PrintLayout, ExportOptions


class FooterSourceTests(unittest.TestCase):
    def test_description_and_footer_round_trip_independently_as_literal_text(self):
        song = Song([LyricLine('Sing')], description='Header notes [C]',
                    footer='Credits {literal} [G] \\ text\n\n版权 <b>plain</b>')
        self.assertEqual(chordpro.loads(chordpro.dumps(song)), song)
        source = chordpro.dumps(song)
        self.assertIn('chordeditor_description', source)
        self.assertIn('chordeditor_footer', source)
        song.footer = ''
        self.assertNotIn('chordeditor_footer', chordpro.dumps(song))
        self.assertEqual(chordpro.loads(chordpro.dumps(song)).description, 'Header notes [C]')

    def test_invalid_or_duplicate_footer_is_reported(self):
        for value in ['not-json', '[]', '12', 'null', '']:
            with self.subTest(value=value), self.assertRaises(chordpro.SourceError):
                chordpro.loads('{meta: chordeditor_footer ' + value + '}')
        with self.assertRaises(chordpro.SourceError):
            chordpro.loads('{meta: chordeditor_footer "one"}\n{meta: chordeditor_footer "two"}')


class FooterUiTests(unittest.TestCase):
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

    def test_bottom_footer_control_keyboard_undo_and_empty_collapse(self):
        session = self.window.load_document('{title: Song}\n{comment: Verse}\n[C]Sing')
        QTest.qWait(self.app.doubleClickInterval() + 80)
        sheet = session.scroll.widget()
        footer = sheet.footer
        self.assertTrue(footer.add_button.isVisible())
        self.assertTrue(footer.editor.isHidden())
        self.assertGreater(footer.mapTo(sheet, QPoint()).y(), sheet.end_divider.y())
        footer.add_button.click()
        QTest.keyClicks(footer.editor, 'Credits [C]')
        self.assertEqual(session.song.footer, 'Credits [C]')
        self.assertEqual(session.song.description, '')
        self.assertTrue(session.dirty)
        QTest.keyClick(footer.editor, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
        self.app.processEvents()
        self.assertEqual(session.song.footer, 'Credits [C')
        footer = session.scroll.widget().footer
        footer.expand()
        QTest.keyClick(footer.editor, Qt.Key.Key_Z,
                       Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(session.song.footer, 'Credits [C]')
        footer = session.scroll.widget().footer
        footer.editor.setFocus()
        footer.editor.clear()
        footer.editor.clearFocus()
        self.app.processEvents()
        self.assertEqual(session.song.footer, '')
        self.assertTrue(footer.editor.isHidden())
        self.assertTrue(footer.add_button.isVisible())

    def test_footer_save_source_and_tabs_remain_independent(self):
        first = self.window.load_document('{title: First}\n[C]Sing')
        first.scroll.widget().description.editor.setPlainText('Header notes')
        first.scroll.widget().footer.editor.setPlainText('First footer\n[plain text]')
        second = self.window.load_document('{title: Second}\n[G]Again')
        second.scroll.widget().footer.editor.setPlainText('Second footer')
        self.window.return_to_start()
        self.window.activate_session(0)
        first.source_toggle.click()
        self.assertIn('chordeditor_footer', first.source.toPlainText())
        first.source_toggle.click()
        self.assertEqual(first.scroll.widget().footer.editor.toPlainText(), 'First footer\n[plain text]')
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / 'first.cho'
            with patch.object(QFileDialog, 'getSaveFileName', return_value=(str(path), '')), \
                 patch.object(self.window, 'remember'):
                self.assertTrue(first.save_song())
            restored = chordpro.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(restored.description, 'Header notes')
            self.assertEqual(restored.footer, 'First footer\n[plain text]')
        self.assertEqual(second.song.footer, 'Second footer')
        self.assertEqual(second.song.description, '')

    def test_footer_reserves_space_and_repeats_once_on_every_pdf_page(self):
        for options in [ExportOptions(), ExportOptions(columns=2, scale=125, orientation='landscape')]:
            with self.subTest(options=options):
                song = Song([LyricLine('Original test lyric ' + str(i)) for i in range(100)],
                            description='Header description', footer='CCLI LICENSE 12345\nPlain footer [C]')
                layout = PrintLayout(song, options)
                self.assertGreater(len(layout.pages), 1)
                self.assertGreater(layout.footer_top, layout.bottom)
                for page in layout.pages:
                    for _, y, row in page:
                        self.assertLessEqual(y + row.height, layout.bottom + .1)
                with tempfile.TemporaryDirectory() as folder:
                    path = Path(folder) / 'footer.pdf'
                    layout.export_pdf(path)
                    if options.columns == 1:
                        self.assertEqual(pdf_import.import_pdf(path).footer, song.footer)
                    with pdfplumber.open(path) as document:
                        self.assertEqual(len(document.pages), len(layout.pages))
                        for page in document.pages:
                            text = page.extract_text()
                            self.assertEqual(text.count('CCLI LICENSE 12345'), 1)
                            self.assertEqual(text.count('Plain footer [C]'), 1)
                            words = page.extract_words()
                            footer_word = next(word for word in words if word['text'] == 'CCLI')
                            self.assertGreater(footer_word['top'], layout.bottom)

    def test_oversized_footer_is_reported_without_truncation(self):
        song = Song([LyricLine('Sing')], footer='A footer line\n' * 500)
        with self.assertRaisesRegex(ValueError, 'footer is too long'):
            PrintLayout(song, ExportOptions())
        self.assertEqual(song.footer.count('A footer line'), 500)
