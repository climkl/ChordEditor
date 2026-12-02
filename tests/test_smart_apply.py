"""Chord mapping, section menus, and session integration for Smart Copy."""

from copy import deepcopy
import os
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint
from PySide6.QtGui import QContextMenuEvent
from PySide6.QtWidgets import QApplication, QLineEdit, QMessageBox

from chord_editor.domain.document import Chord, LyricLine
from chord_editor.domain.sections import section_blocks
from chord_editor.domain.smart_apply import map_anchor, plan_smart_apply
from chord_editor.services import chordpro
from chord_editor.ui.editor_session import EditorSession
from chord_editor.ui.section_menu import section_menu


class SmartApplyTests(unittest.TestCase):
    def test_word_starts_and_inside_word_anchors(self):
        self.assertEqual(map_anchor("Walking down the road tonight", "Waiting for the morning light", 17), 16)
        self.assertEqual(map_anchor("Gloria", "Morning", 3), 4)
        self.assertEqual(map_anchor("one two three", "a much longer set of words", 4), 14)
        self.assertEqual(map_anchor("a b", "new words", 3), 9)
        self.assertEqual(map_anchor("  one", "new word", 0), 0)
        self.assertEqual(map_anchor("", "", 0), 0)

    def test_preserves_multiple_chords_order_and_source_independence(self):
        song = chordpro.loads("{c: Verse 1}\n[C]Glo[Dm][G]ria\n{c: Verse 2}\nMorning")
        original = deepcopy(song)
        plan = plan_smart_apply(*section_blocks(song))
        self.assertEqual(song, original)
        self.assertEqual(plan.transfers[0].chords, [Chord(0, "C"), Chord(4, "Dm"), Chord(4, "G")])
        self.assertIsNot(plan.transfers[0].chords[0], song.lines[1].chords[0])
        song.lines[3].chords = plan.transfers[0].chords
        self.assertEqual(chordpro.loads(chordpro.dumps(song)), song)
        song.lines[3].chords[0].symbol = "F"
        self.assertEqual(song.lines[1].chords[0].symbol, "C")

    def test_skips_separators_directives_and_instrumental_rows_and_reports_mismatch(self):
        song = chordpro.loads("{sov: Verse 1}\n[C]Sing\n\n{ci: Softly}\n[G] | [D]\nAgain\n{eov}\n"
                              "{sov: Verse 2}\nNew\n[F]Already\nExtra\n{unknown: retained}\n{eov}")
        plan = plan_smart_apply(*section_blocks(song))
        self.assertEqual((plan.source_lines, plan.target_lines), (2, 3))
        self.assertEqual(len(plan.transfers), 1)
        self.assertEqual(song.lines[plan.transfers[0].line_index].text, "New")

    def test_keep_replace_and_noop(self):
        song = chordpro.loads("{c: One}\n[C]Sing\n{c: Two}\n[G]Again")
        source, target = section_blocks(song)
        plan = plan_smart_apply(source, target)
        self.assertEqual(plan.transfers, [])
        self.assertEqual(plan.kept_lines, 1)
        self.assertEqual(plan_smart_apply(source, target, replace=True).transfers[0].chords, [Chord(0, "C")])
        with self.assertRaises(ValueError):
            plan_smart_apply(source, source)
        target.rows[0][1].chords[0].symbol = "C"
        self.assertFalse(plan_smart_apply(source, target, replace=True).transfers)

    def test_identical_text_retains_exact_offsets(self):
        for offset in range(11):
            self.assertEqual(map_anchor(" same word ", " same word ", offset), offset)

    def test_shorter_destination_keeps_anchor_order_and_valid_boundaries(self):
        source, target = "many different words inside this line", "short phrase"
        offsets = [map_anchor(source, target, index) for index in range(len(source) + 1)]
        self.assertEqual(offsets, sorted(offsets))
        self.assertTrue(all(0 <= offset <= len(target) for offset in offsets))


class SmartApplyUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.session = EditorSession("{c: Verse 1}\n[C]Sing [G]along\n{c: Verse 2}\nWait tonight")
        self.addCleanup(self.session.deleteLater)

    @staticmethod
    def menu_factory(choose):
        # Shiboken binds exec per instance, so replace that instance's method.
        def create(*args):
            menu = section_menu(*args)
            menu.exec = lambda *position: choose(menu)
            return menu
        return create

    def test_cancel_overwrite_does_not_mutate_song(self):
        self.session.load_document("{c: One}\n[C]Sing\n{c: Two}\n[G]Again")
        original = deepcopy(self.session.song)
        with patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Cancel) as warning:
            self.session.smart_copy_to(0, 1)
        warning.assert_called_once()
        self.assertEqual(self.session.song, original)
        self.assertFalse(self.session.dirty)
        self.assertEqual(self.session.history, [])
        with patch.object(QMessageBox, "warning", return_value=QMessageBox.StandardButton.Yes):
            self.session.smart_copy_to(0, 1)
        self.assertEqual(self.session.song.lines[3].chords, [Chord(0, "C")])
        self.session.undo()
        self.assertEqual(self.session.song, original)

    def test_copy_applies_immediately_as_one_edit_with_undo_redo_and_source_sync(self):
        original = chordpro.dumps(self.session.song)
        other = EditorSession(original)
        self.addCleanup(other.deleteLater)
        with patch.object(QMessageBox, "warning") as warning:
            self.session.smart_copy_to(0, 1)
        warning.assert_not_called()
        applied = chordpro.dumps(self.session.song)
        self.assertIn("[C]Wait [G]tonight", applied)
        self.assertEqual(len(self.session.history), 1)
        self.assertTrue(self.session.dirty)
        self.assertEqual(chordpro.dumps(other.song), original)
        self.assertFalse(other.dirty)
        self.session.undo()
        self.assertEqual(chordpro.dumps(self.session.song), original)
        self.session.redo()
        self.assertEqual(chordpro.dumps(self.session.song), applied)
        self.session.source_toggle.click()
        self.assertEqual(self.session.source.toPlainText(), applied)

    def test_pending_chord_is_committed_before_planning(self):
        lane = self.session.scroll.widget().line_rows[1].lyric.lane
        lane.edit_chord(lane.line.chords[0])
        lane.inline_editor.setText("Dm7/G")
        def choose_destination(menu, *args):
            self.assertIsNone(lane.inline_editor)
            return menu.actions()[0].menu().actions()[0]
        with patch("chord_editor.ui.song_sheet.section_menu", side_effect=self.menu_factory(choose_destination)):
            self.session.scroll.widget().show_section_menu(0, QPoint())
        self.assertEqual(self.session.song.lines[3].chords[0].symbol, "Dm7/G")
        self.session.undo()
        self.assertEqual(self.session.song.lines[1].chords[0].symbol, "Dm7/G")
        self.assertEqual(self.session.song.lines[3].chords, [])

    def test_no_chords_or_no_destinations_disables_copy(self):
        for source in ("{c: Verse}\nWords\n{c: Chorus}\nAgain", "{c: Verse}\n[C]Sing"):
            menu = section_menu(chordpro.loads(source), 0)
            self.addCleanup(menu.deleteLater)
            self.assertFalse(menu.actions()[0].isEnabled())

    def test_menu_lists_other_sections_and_disambiguates_duplicate_names(self):
        song = chordpro.loads("{c: Verse}\n[C]Sing\n{c: Chorus}\nAgain\n{c: Verse}\nMore")
        menu = section_menu(song, 0)
        self.addCleanup(menu.deleteLater)
        actions = menu.actions()[0].menu().actions()
        self.assertEqual([action.text() for action in actions], ["Chorus", "Verse (section 3)"])
        self.assertEqual([action.data() for action in actions], [1, 2])
        song.lines.extend(chordpro.loads("{c: Bridge}\nNew").lines)
        menu = section_menu(song, 0)
        self.addCleanup(menu.deleteLater)
        self.assertEqual(menu.actions()[0].menu().actions()[-1].text(), "Bridge")

    def test_right_click_on_header_and_lyrics_opens_source_menu(self):
        captured = []
        def choose_destination(menu, *args):
            captured.append(menu.actions()[0].text())
            return menu.actions()[0].menu().actions()[0]
        for field_name in ("sectionHeader", "lyricText"):
            sheet = self.session.scroll.widget()
            field = sheet.section_cards[0][1].findChild(QLineEdit, field_name)
            with patch("chord_editor.ui.song_sheet.section_menu", side_effect=self.menu_factory(choose_destination)):
                point = QPoint(2, 2)
                QApplication.sendEvent(field, QContextMenuEvent(QContextMenuEvent.Reason.Mouse, point, field.mapToGlobal(point)))
            self.assertEqual(self.session.song.lines[3].chords, [Chord(0, "C"), Chord(5, "G")])
            self.session.undo()
        self.assertEqual(captured, ["Smart Copy Section Chords To", "Smart Copy Section Chords To"])

    def test_dismiss_menu_leaves_song_unchanged(self):
        original = deepcopy(self.session.song)
        with patch("chord_editor.ui.song_sheet.section_menu", side_effect=self.menu_factory(lambda menu: None)):
            self.session.scroll.widget().show_section_menu(0, QPoint())
        self.assertEqual(self.session.song, original)
        self.assertFalse(self.session.dirty)
