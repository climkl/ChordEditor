"""Create and edit ordered chord clusters through the visual editor."""

import os
from pathlib import Path
import tempfile
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from chord_editor.services import chordpro
from chord_editor.ui.editor_session import EditorSession
from chord_editor.ui.lyric_line import LyricLineWidget


class ChordClusterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.session = EditorSession("[Eb]He is")
        self.session.show()
        self.session.activateWindow()
        self.app.processEvents()

    def tearDown(self):
        self.session.commit_inline_edits()
        self.session.dirty = False
        self.session.close()
        self.session.deleteLater()

    def lane(self):
        return self.session.findChild(LyricLineWidget).lane

    def test_plus_and_shift_enter_build_ordered_cluster_and_round_trip(self):
        lane = self.lane()
        QTest.mouseClick(lane.buttons[0], Qt.MouseButton.LeftButton)
        self.assertTrue(lane.another_button.isVisible())
        QTest.mouseClick(lane.another_button, Qt.MouseButton.LeftButton)
        for symbol in ("Eb2(#4)", "Eb/F", "F7sus"):
            self.assertTrue(lane.inline_editor.hasFocus())
            QTest.keyClicks(lane.inline_editor, symbol)
            QTest.keyClick(lane.inline_editor, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
        QTest.keyClicks(lane.inline_editor, "Bb")
        QTest.keyClick(lane.inline_editor, Qt.Key.Key_Return)
        expected = "[Eb][Eb2(#4)][Eb/F][F7sus][Bb]He is"
        self.assertEqual(chordpro.dumps(self.session.song), expected)
        self.assertTrue(all(chord.offset == 0 for chord in lane.line.chords))
        self.assertEqual({button.y() for button in lane.buttons}, {0})
        self.assertEqual(lane.height(), 29)
        for first, second in zip(lane.buttons, lane.buttons[1:]):
            self.assertGreater(second.x(), first.geometry().right())
        self.assertTrue(self.session.dirty)
        self.assertTrue(lane.another_button.isHidden())
        self.session.source_toggle.click()
        self.assertEqual(self.session.source.toPlainText(), expected)
        self.session.source_toggle.click()
        self.assertEqual(chordpro.dumps(self.session.song), expected)
        self.assertEqual({button.y() for button in self.lane().buttons}, {0})
        self.session.undo()
        self.assertEqual(chordpro.dumps(self.session.song), "[Eb][Eb2(#4)][Eb/F][F7sus]He is")
        self.session.redo()
        self.assertEqual(chordpro.dumps(self.session.song), expected)

    def test_editing_and_inserting_inside_existing_cluster_preserves_order(self):
        self.session.load_document("[Eb][Eb/F][Bb]He is")
        self.app.processEvents()
        lane = self.lane()
        button = lane.buttons[1]
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        self.assertEqual(lane.inline_editor.x(), max(0, button.x()))
        self.assertEqual(lane.inline_editor.y(), button.y())
        QTest.keyClicks(lane.inline_editor, "F7sus")
        QTest.mouseClick(lane.another_button, Qt.MouseButton.LeftButton)
        QTest.keyClicks(lane.inline_editor, "Gm")
        QTest.keyClick(lane.inline_editor, Qt.Key.Key_Return)
        self.assertEqual(chordpro.dumps(self.session.song), "[Eb][F7sus][Gm][Bb]He is")
        self.session.undo()
        self.assertEqual(chordpro.dumps(self.session.song), "[Eb][F7sus][Bb]He is")
        self.session.undo()
        self.assertEqual(chordpro.dumps(self.session.song), "[Eb][Eb/F][Bb]He is")

    def test_empty_or_cancelled_extra_draft_does_not_dirty_song(self):
        lane = self.lane()
        lane.edit_chord(lane.line.chords[0])
        for _ in range(3):
            QTest.keyClick(lane.inline_editor, Qt.Key.Key_Return, Qt.KeyboardModifier.ShiftModifier)
        QTest.keyClicks(lane.inline_editor, "Gm")
        QTest.keyClick(lane.inline_editor, Qt.Key.Key_Escape)
        self.assertEqual(chordpro.dumps(self.session.song), "[Eb]He is")
        self.assertFalse(self.session.dirty)

    def test_imported_nearby_anchors_remain_on_one_row_after_editing(self):
        # Character offsets reproduced from the supplied PDF import.
        from chord_editor.domain.document import Chord
        self.session.load_document("The light from getting through? We do")
        lane = self.lane()
        anchors = [(4, "Eb"), (23, "Eb2(#4)"), (31, "Eb"),
                   (35, "Bb"), (37, "Bb2sus"), (37, "Bb")]
        lane.line.chords = [Chord(offset, symbol) for offset, symbol in anchors]
        lane.refresh()
        self.session.visual_changed()
        self.app.processEvents()
        button = lane.buttons[-2]
        QTest.mouseClick(button, Qt.MouseButton.LeftButton)
        QTest.keyClick(lane.inline_editor, Qt.Key.Key_Return)
        self.app.processEvents()
        self.assertEqual(lane.height(), 29)
        self.assertEqual({button.y() for button in lane.buttons}, {0})
        for first, second in zip(lane.buttons, lane.buttons[1:]):
            self.assertGreater(second.x(), first.geometry().right())
        self.assertEqual([(c.offset, c.symbol) for c in lane.line.chords], anchors)

    def test_pending_extra_chord_saves_at_internal_anchor_without_affecting_other_session(self):
        other = EditorSession("[D]Other")
        self.addCleanup(other.deleteLater)
        self.addCleanup(other.close)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "cluster.cho"
            self.session.load_document("Glo[C][G]ria", path)
            self.app.processEvents()
            lane = self.lane()
            lane.edit_chord(lane.line.chords[0])
            QTest.mouseClick(lane.another_button, Qt.MouseButton.LeftButton)
            QTest.keyClicks(lane.inline_editor, "Am")
            self.assertTrue(self.session.save_song())
            self.assertEqual(path.read_text(encoding="utf-8"), "Glo[C][Am][G]ria")
            self.assertEqual([c.offset for c in lane.line.chords], [3, 3, 3])
            self.assertFalse(self.session.dirty)
        self.assertEqual(chordpro.dumps(other.song), "[D]Other")
        self.assertFalse(other.dirty)


if __name__ == "__main__":
    unittest.main()
