"""Crowded chords remain ordered and readable in the editor and export."""

import os
from pathlib import Path
import tempfile
import unittest

import pdfplumber

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QTextLayout
from PySide6.QtWidgets import QApplication
from shiboken6 import delete

from chord_editor.services import chordpro
from chord_editor.domain.preferences import set_preference
from chord_editor.ui.lyric_line import LyricLineWidget
from chord_editor.ui.print_layout import ExportOptions, PrintLayout
from chord_editor.ui.song_sheet import SongSheet
from chord_editor.ui.theme import apply_theme


class AlignmentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_editor_chords_follow_anchors_and_crowded_chords_stay_beside_each_other(self):
        old_style = self.app.styleSheet()
        self.addCleanup(self.app.setStyleSheet, old_style)
        apply_theme(self.app, dark=False)
        for source in ("[E]End 2", "[Cmaj7]How", "[Cmaj7][D]Glo[E]ria[F]aaa", "A[E]V fi café 😀[G] end"):
            with self.subTest(source=source):
                song = chordpro.loads(source)
                sheet = SongSheet(song)
                try:
                    sheet.show()
                    self.app.processEvents()
                    row = sheet.findChild(LyricLineWidget)
                    for position in (0, len(row.editor.text())):
                        row.editor.setCursorPosition(row.editor.utf16_offset(row.editor.text(), position))
                        self.app.processEvents()
                        last_right = None
                        for button in row.lane.buttons:
                            expected_x = max(0, round(row.editor.anchor_x(button.chord.offset) - button.text_x()))
                            if last_right is not None:
                                expected_x = max(expected_x, last_right)
                            self.assertEqual(button.x(), expected_x)
                            self.assertEqual(button.y(), 0)
                            self.assertTrue(row.lane.rect().contains(button.geometry()))
                            self.assertLessEqual(button.geometry().bottom(), row.lane.height())
                            last_right = button.geometry().right() + 5
                        for i, first in enumerate(row.lane.buttons):
                            for second in row.lane.buttons[i + 1:]:
                                self.assertFalse(first.geometry().intersects(second.geometry()))
                    self.assertEqual(chordpro.dumps(song), source)
                finally:
                    sheet.close()
                    delete(sheet)

    def test_export_crowded_chords_stay_beside_each_other_in_order(self):
        source = "[Cmaj7][D]Glo[E]ria[F]aaa"
        song = chordpro.loads(source)
        for scale in (60, 100, 180):
            layout = PrintLayout(song, ExportOptions(columns=2, scale=scale))
            row = next(row for page in layout.pages for _, _, row in page if row.text)
            self.assertEqual([symbol for _, symbol in row.chords], ["Cmaj7", "D", "E", "F"])
            shaped = QTextLayout(row.text, layout.fonts["lyric"])
            shaped.beginLayout()
            text_line = shaped.createLine()
            shaped.endLayout()
            from chord_editor.ui.chord_text import chord_width
            last_right = 0
            for chord, (x, symbol) in zip(song.lines[0].chords, row.chords):
                self.assertAlmostEqual(x, max(text_line.cursorToX(chord.offset)[0], last_right))
                last_right = x + chord_width(symbol, layout.fonts["chord"]) + 4 * scale / 100
            self.assertEqual(row.extra_chord_levels, 0)
            self.assertEqual(chordpro.dumps(song), source)

    def test_actual_pdf_places_crowded_chords_beside_each_other(self):
        layout = PrintLayout(chordpro.loads("[C][D]Glo[E]ria"), ExportOptions())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "alignment.pdf"
            layout.export_pdf(path)
            with pdfplumber.open(path) as document:
                chars = document.pages[0].dedupe_chars().chars
                lyrics = [char for char in chars if abs(char["size"] - 11) < 0.01]
                chords = [char for char in chars if abs(char["size"] - 10) < 0.01]
                self.assertEqual([char["text"] for char in chords], ["C", "D", "E"])
                for chord, lyric in zip(chords, (lyrics[0], lyrics[0], lyrics[3])):
                    self.assertLess(chord["bottom"], lyric["top"])
                    self.assertAlmostEqual(chord["top"], chords[0]["top"], delta=0.1)
                for first, second in zip(chords, chords[1:]):
                    self.assertGreater(second["x0"], first["x1"])

    def test_export_imported_nearby_anchors_stay_on_one_row(self):
        from chord_editor.domain.document import Chord, LyricLine, Song
        from chord_editor.ui.chord_text import chord_width
        anchors = [(4, "Eb"), (23, "Eb2(#4)"), (31, "Eb"),
                   (35, "Bb"), (37, "Bb2sus"), (37, "Bb")]
        line = LyricLine("The light from getting through? We do",
                         [Chord(offset, symbol) for offset, symbol in anchors])
        song = Song([line])
        # Imported songs use this bundled font; system font widths vary by OS.
        set_preference(song, "font", "Noto Sans")
        layout = PrintLayout(song, ExportOptions(columns=2))
        rows = [row for page in layout.pages for _, _, row in page]
        self.assertEqual(len(rows), 1)
        self.assertEqual([symbol for _, symbol in rows[0].chords], [symbol for _, symbol in anchors])
        self.assertEqual(rows[0].extra_chord_levels, 0)
        for (x, symbol), (following, _) in zip(rows[0].chords, rows[0].chords[1:]):
            self.assertGreater(following, x + chord_width(symbol, layout.fonts["chord"]))
        self.assertEqual([(c.offset, c.symbol) for c in line.chords], anchors)

    def test_export_long_same_anchor_group_wraps_without_losing_chords(self):
        source = "[Cmaj7]" * 40 + "Sing"
        song = chordpro.loads(source)
        layout = PrintLayout(song, ExportOptions(columns=2, scale=180))
        from chord_editor.ui.chord_text import chord_width
        rows = [row for page in layout.pages for _, _, row in page]
        self.assertEqual(sum(len(row.chords) for row in rows), 40)
        for row in rows:
            self.assertEqual(row.extra_chord_levels, 0)
            for x, symbol in row.chords:
                self.assertLessEqual(x + chord_width(symbol, layout.fonts["chord"]), layout.column_width)
        self.assertEqual(chordpro.dumps(song), source)
