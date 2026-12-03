"""Chord-only rows remain real chords throughout editing and export."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QFileDialog, QLabel

from chord_editor.domain.document import Chord, LyricLine
from chord_editor.services import chordpro
from chord_editor.ui.editor_session import EditorSession
from chord_editor.ui.lyric_line import LyricLineWidget
from chord_editor.ui.print_layout import PrintLayout, ExportOptions
from chord_editor.ui.chord_text import chord_width


class ChordOnlyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = EditorSession("{key: C}\n{comment: Intro}\n")
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        self.window.dirty = False
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def row(self):
        return self.window.findChild(LyricLineWidget)

    def add_chord(self, symbol):
        lane = self.row().lane
        lane.edit_chord(None, len(lane.line.text))
        QTest.keyClicks(lane.inline_editor, symbol)
        QTest.keyClick(lane.inline_editor, Qt.Key.Key_Return)
        self.app.processEvents()

    def test_first_chord_collapses_empty_lyrics_and_plus_appends_in_order(self):
        row = self.row()
        self.assertFalse(row.editor.isHidden())
        self.add_chord("C")
        self.assertTrue(row.editor.isHidden())
        self.assertTrue(row.line.is_chord_only)
        self.assertEqual(self.window.findChild(QLabel, "lineCount").text(), "1 line")
        self.assertEqual(row.line.text, "")
        row.lane.set_hovered(True)
        self.assertTrue(row.lane.append_button.isVisible())
        row.lane.append_button.click()
        self.assertGreater(row.lane.inline_editor.x(), row.lane.buttons[0].x())
        QTest.keyClicks(row.lane.inline_editor, "G/B")
        QTest.keyClick(row.lane.inline_editor, Qt.Key.Key_Return)
        self.assertEqual(row.line.chords, [Chord(0, "C"), Chord(0, "G/B")])
        self.assertGreater(row.lane.buttons[1].x(), row.lane.buttons[0].geometry().right())
        self.assertEqual(chordpro.loads(chordpro.dumps(self.window.song)), self.window.song)
        self.window.undo()
        self.assertEqual(self.row().line.chords, [Chord(0, "C")])
        self.window.undo()
        self.assertFalse(self.row().editor.isHidden())

    def test_lyrics_can_be_added_later_and_removing_last_chord_restores_blank_row(self):
        self.add_chord("C")
        row = self.row()
        row.lane.lyrics_button.click()
        self.assertTrue(row.editor.isVisible())
        QTest.keyClicks(row.editor, "Sing")
        self.assertFalse(row.line.is_chord_only)
        self.assertEqual(row.line.text, "Sing")
        self.window.undo()
        # Undo each lyric edit until only the original chord remains.
        while self.row().line.text:
            self.window.undo()
        row = self.row()
        self.assertTrue(row.editor.isHidden())
        row.lane.edit_chord(row.line.chords[0])
        row.lane.inline_editor.clear()
        row.lane.finish_edit(True)
        self.assertFalse(row.editor.isHidden())
        self.assertEqual(row.line, LyricLine())

    def test_pending_chord_commits_on_save_and_transpose_remains_undoable(self):
        self.add_chord("C")
        lane = self.row().lane
        lane.append_button.click()
        lane.inline_editor.setText("G/B")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "intro.cho"
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "")):
                self.assertTrue(self.window.save_song())
            self.assertEqual(chordpro.loads(path.read_text(encoding="utf-8")), self.window.song)
        original = chordpro.dumps(self.window.song)
        self.window.transpose_by(1)
        self.assertEqual([c.symbol for c in self.row().line.chords], ["Db", "Ab/C"])
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), original)
        self.assertTrue(self.row().editor.isHidden())

    def test_bar_markers_and_chords_share_one_lane_and_font(self):
        self.window.load_document("| [C] | [F2] | [G/B] |")
        row = self.row()
        self.assertTrue(row.editor.isHidden())
        tokens = row.line.chord_only_tokens()
        self.assertEqual([item if isinstance(item, str) else item.symbol for item in tokens],
                         ["|", "C", "|", "F2", "|", "G/B", "|"])
        self.assertEqual(len(row.lane._markers), 4)
        self.assertEqual(len(row.lane.buttons), 3)
        self.assertTrue(all(button.font() == row.lane.buttons[0].font() for button in row.lane.buttons))
        self.assertEqual(chordpro.loads(chordpro.dumps(self.window.song)), self.window.song)

    def test_typed_bar_appends_after_same_boundary_chords_and_round_trips(self):
        self.window.load_document("[C][G]")
        lane = self.row().lane
        lane.append_button.click()
        QTest.keyClicks(lane.inline_editor, "|")
        QTest.keyClick(lane.inline_editor, Qt.Key.Key_Return)
        self.assertEqual(chordpro.dumps(self.window.song), "[C][G]|")
        self.assertEqual([symbol for _, symbol in lane._markers], ["|"])
        lane.append_button.click()
        QTest.keyClicks(lane.inline_editor, "Am")
        QTest.keyClick(lane.inline_editor, Qt.Key.Key_Return)
        self.assertEqual(chordpro.dumps(self.window.song), "[C][G]|[Am]")
        self.assertEqual(chordpro.loads(chordpro.dumps(self.window.song)), self.window.song)
        self.window.undo()
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), "[C][G]")
        self.window.redo()
        self.assertEqual(chordpro.dumps(self.window.song), "[C][G]|")

    def test_typed_marker_before_and_replacing_same_boundary_chords(self):
        self.window.load_document("[C][C][G]")
        lane = self.row().lane
        lane.edit_chord(lane.line.chords[1])
        lane.inline_editor.setText(":|")
        lane.finish_edit(True)
        self.assertEqual(chordpro.dumps(self.window.song), "[C]:|[G]")
        lane.edit_chord(None, 0)
        lane.inline_editor.setText("||")
        lane.finish_edit(True)
        self.assertEqual(chordpro.dumps(self.window.song), "||[C]:|[G]")
        self.assertEqual(lane.editor.text(), lane.line.text)
        self.assertTrue(self.row().editor.isHidden())

    def test_pending_marker_commits_on_save(self):
        self.window.load_document("[C][G]")
        lane = self.row().lane
        lane.append_button.click()
        lane.inline_editor.setText("|")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "bars.cho"
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "")):
                self.assertTrue(self.window.save_song())
            self.assertEqual(path.read_text(encoding="utf-8"), "[C][G]|")
        self.assertFalse(self.window.dirty)

    def test_bar_buttons_edit_select_cancel_delete_and_undo(self):
        original = "[C]|[G] :|"
        self.window.load_document(original)
        lane = self.row().lane
        button = lane.marker_buttons[0]
        self.assertEqual(button.objectName(), lane.buttons[0].objectName())
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.assertEqual(lane.inline_editor.selectedText(), "|")
        self.assertEqual(lane.inline_editor.x(), button.x())
        lane.inline_editor.setText("||")
        QTest.keyClick(lane.inline_editor, Qt.Key.Key_Escape)
        self.assertEqual(chordpro.dumps(self.window.song), original)
        QTest.mouseClick(lane.marker_buttons[0], Qt.MouseButton.LeftButton)
        QTest.keyClicks(lane.inline_editor, "||")
        QTest.keyClick(lane.inline_editor, Qt.Key.Key_Return)
        self.assertEqual(chordpro.dumps(self.window.song), "[C]||[G] :|")
        self.assertEqual(self.row().line.chords, [Chord(0, "C"), Chord(2, "G")])
        QTest.mouseClick(lane.marker_buttons[0], Qt.MouseButton.LeftButton)
        QTest.keyClick(lane.inline_editor, Qt.Key.Key_Backspace)
        QTest.keyClick(lane.inline_editor, Qt.Key.Key_Return)
        self.assertEqual(chordpro.dumps(self.window.song), "[C][G] :|")
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), "[C]||[G] :|")
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), original)

    def test_marker_can_become_chord_without_reordering_neighbors(self):
        self.window.load_document("[C]|[G][Am]")
        lane = self.row().lane
        lane.marker_buttons[0].click()
        lane.inline_editor.setText("F")
        self.window.change_view(1)
        self.assertEqual(self.window.source.toPlainText(), "[C][F][G][Am]")
        self.assertEqual(chordpro.loads(chordpro.dumps(self.window.song)), self.window.song)

    def test_marker_only_line_stays_editable_after_last_chord_is_removed(self):
        self.window.load_document("[C]|")
        lane = self.row().lane
        lane.buttons[0].click()
        lane.inline_editor.clear()
        lane.finish_edit(True)
        self.assertTrue(self.row().line.is_chord_only)
        self.assertTrue(self.row().editor.isHidden())
        lane.marker_buttons[0].click()
        lane.inline_editor.clear()
        lane.finish_edit(True)
        self.assertEqual(chordpro.dumps(self.window.song), "")
        self.assertFalse(self.row().editor.isHidden())

    def test_chord_only_controls_align_with_row_handle_after_lyric_transitions(self):
        self.window.load_document("[A][E][B][E]")
        self.app.processEvents()
        frame = self.window.scroll.widget().line_rows[0]
        row = frame.lyric

        def assert_centered():
            lane = row.lane
            handle_center = frame.handle.geometry().center().y()
            lane.set_hovered(True)
            for control in [*lane.buttons, lane.append_button, lane.lyrics_button]:
                center = control.mapTo(frame, control.rect().center()).y()
                self.assertEqual(center, handle_center)
            lane.edit_chord(lane.buttons[0].chord)
            field = lane.inline_editor
            self.assertLessEqual(abs(field.mapTo(frame, field.rect().center()).y() - handle_center), 1)
            lane.finish_edit(False)

        assert_centered()
        row.show_lyrics()
        QTest.keyClicks(row.editor, "Sing")
        self.app.processEvents()
        self.assertEqual(row.lane.height(), 29)
        self.assertEqual([button.y() for button in row.lane.buttons], [0, 0, 0, 0])
        first = row.lane.buttons[0]
        # At the left edge, keep the padded chord box inside the lane.
        self.assertAlmostEqual(first.x() + first.text_x(),
                               max(first.text_x(), row.editor.anchor_x(first.chord.offset)), delta=0.5)
        for first, second in zip(row.lane.buttons, row.lane.buttons[1:]):
            self.assertGreater(second.x(), first.geometry().right())
        row.editor.selectAll()
        QTest.keyClick(row.editor, Qt.Key.Key_Backspace)
        row.lane.setFocus()
        QTest.qWait(1)
        self.assertTrue(row.editor.isHidden())
        assert_centered()

    def test_chord_only_interactions_do_not_preview_lyric_anchors(self):
        for source in ("[C][G]", "| [C] | [G] :|"):
            with self.subTest(source=source):
                self.window.load_document("{comment: Interlude}\n" + source)
                self.app.processEvents()
                row = self.row()
                lane = row.lane
                chord = row.line.chords[0]
                lane.hover_chord(chord, True)
                self.assertIsNone(row.editor.anchor_preview)
                # Painting a hovered interlude must never look for a lyric
                # character to connect to, including visible bar markers.
                with patch.object(row.editor, "preview_span", wraps=row.editor.preview_span) as preview:
                    lane.grab()
                    preview.assert_not_called()
                lane.preview_pointer(lane.buttons[0].x())
                self.assertIsNone(row.editor.anchor_preview)
                lane.edit_chord(chord)
                self.assertIsNone(row.editor.anchor_preview)
                lane.finish_edit(False)
                lane.show_drop_anchor(chord.offset)
                self.assertIsNone(row.editor.anchor_preview)
                lane.show_drop_anchor(None)
                self.assertEqual(chordpro.dumps(self.window.song), "{comment: Interlude}\n" + source)

    def test_chord_only_pdf_rows_use_chord_font_wrap_and_hide_in_lyrics_only_export(self):
        self.window.load_document("{comment: Intro}\n" + "[F#m7/C#]" * 50)
        layout = PrintLayout(self.window.song, ExportOptions(columns=2))
        rows = [row for page in layout.pages for _, _, row in page if row.kind != "section"]
        self.assertGreater(len(rows), 1)
        self.assertEqual([symbol for row in rows for _, symbol in row.chords], ["F#m7/C#"] * 50)
        for row in rows:
            self.assertEqual(row.text, "")
            self.assertEqual(row.height, layout.line_height("chord") + 2)
            for x, symbol in row.chords:
                self.assertLessEqual(x + chord_width(symbol, layout.fonts["chord"]), layout.column_width)
        plain = PrintLayout(self.window.song, ExportOptions(include_chords=False))
        self.assertFalse(any(row.chords or row.kind == "lyric" for page in plain.pages for _, _, row in page))

    def test_drag_between_chord_only_and_lyric_rows_preserves_symbol_and_undo(self):
        from PySide6.QtCore import QPoint
        self.window.load_document("[C][G/B]\nSing together")
        self.app.processEvents()
        sheet = self.window.scroll.widget()
        source = self.window.song.lines[0]
        target = self.window.song.lines[1]
        chord = source.chords[1]
        lane = sheet.line_rows[1].lyric.lane
        point = lane.mapToGlobal(QPoint(lane.editor.anchor_x(5), 10))
        sheet.begin_chord_drag(source, chord, point)
        sheet.finish_chord_drag(point)
        self.app.processEvents()
        self.assertEqual(target.chords, [Chord(5, 'G/B')])
        self.assertEqual(source.chords, [Chord(0, 'C')])
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), '[C][G/B]\nSing together')
        self.assertTrue(self.row().editor.isHidden())

    def test_ctrl_z_from_unchanged_inline_chord_uses_song_history(self):
        self.window.activateWindow()
        self.add_chord('C')
        self.add_chord('G')
        lane = self.row().lane
        lane.edit_chord(lane.line.chords[-1])
        field = lane.inline_editor
        self.assertFalse(field.isUndoAvailable())
        QTest.keyClick(field, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
        self.app.processEvents()
        self.assertEqual(self.row().line.chords, [Chord(0, 'C')])

    def test_ctrl_z_and_redo_on_chord_draft_keep_local_text_history(self):
        self.add_chord('C')
        self.row().lane.append_button.click()
        field = self.row().lane.inline_editor
        QTest.keyClicks(field, 'G/B')
        QTest.keyClick(field, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(field.text(), '')
        self.assertEqual(self.row().line.chords, [Chord(0, 'C')])
        QTest.keyClick(field, Qt.Key.Key_Y, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(field.text(), 'G/B')
        QTest.keyClick(field, Qt.Key.Key_Return)
        self.assertEqual(self.row().line.chords, [Chord(0, 'C'), Chord(0, 'G/B')])
