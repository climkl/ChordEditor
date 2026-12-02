"""Superscript display preserves ordinary, editable ChordPro symbols."""

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
import unittest

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from chord_editor.services import chordpro
from chord_editor.ui.chord_text import chord_html, chord_runs, chord_width
from chord_editor.ui.editor_session import EditorSession
from chord_editor.ui.lyric_line import LyricLineWidget
from chord_editor.ui.print_layout import ExportOptions, PrintLayout


class ChordTextTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_extensions_keep_root_minor_and_bass_on_baseline(self):
        for symbol, expected in (
            ("G(4)", [("G", False), ("(4)", True)]),
            ("F2", [("F", False), ("2", True)]),
            ("Gsus", [("G", False), ("sus", True)]),
            ("Gsus/B", [("G", False), ("sus", True), ("/B", False)]),
            ("Dsus4", [("D", False), ("sus4", True)]),
            ("F#m7/C#", [("F#m", False), ("7", True), ("/C#", False)]),
            ("Cmaj7", [("C", False), ("maj7", True)]),
            ("G/B", [("G/B", False)]),
            ("N.C.", [("N.C.", False)]),
            ("|", [("|", False)]),
        ):
            with self.subTest(symbol=symbol):
                self.assertEqual(chord_runs(symbol), expected)
        self.assertEqual(chord_html("G(4)  F2"), "G<sup>(4)</sup>  F<sup>2</sup>")
        self.assertEqual(chord_html("Gsus"), "G<sup>sus</sup>")
        self.assertEqual(chord_html("<unknown>"), "&lt;unknown&gt;")

    def test_inline_edit_undo_source_and_export_preserve_symbols(self):
        source = "[G(4)][F2]Sing[Am7/C]along"
        session = EditorSession(source)
        session.show()
        self.app.processEvents()
        try:
            row = session.findChild(LyricLineWidget)
            lane = row.lane
            lane.grab()  # Exercise custom button painting with the active style.
            self.assertEqual([button.text() for button in lane.buttons], ["G(4)", "F2", "Am7/C"])
            lane.edit_chord(row.line.chords[0])
            self.assertEqual(lane.inline_editor.text(), "G(4)")
            lane.inline_editor.setText("G(9)")
            QTest.keyClick(lane.inline_editor, Qt.Key.Key_Return)
            self.assertIn("[G(9)]", chordpro.dumps(session.song))
            session.undo()
            self.assertEqual(chordpro.dumps(session.song), source)
            layout = PrintLayout(session.song, ExportOptions())
            self.assertFalse(layout.page_image(0).isNull())
            symbols = [symbol for page in layout.pages for _, _, row in page for _, symbol in row.chords]
            self.assertEqual(symbols, ["G(4)", "F2", "Am7/C"])
            self.assertLess(chord_width("G(4)", layout.fonts["chord"]),
                            layout.metrics["chord"].horizontalAdvance("G(4)"))
            self.assertEqual(chordpro.loads(chordpro.dumps(session.song)), session.song)
        finally:
            session.dirty = False
            session.close()
            session.deleteLater()
            self.app.processEvents()
