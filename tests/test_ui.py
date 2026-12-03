"""Headless checks of mode switching and loss prevention."""

import os
import json
from collections.abc import Callable
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QElapsedTimer, QEvent, QMimeData, QPoint, QPointF, Qt
from PySide6.QtGui import QEnterEvent, QContextMenuEvent, QDragEnterEvent, QDropEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox, QLineEdit, QFrame

from chord_editor.services import chordpro
from chord_editor.ui.lyric_line import LyricLineWidget
from chord_editor.ui.editor_session import EditorSession
from chord_editor.domain.sections import section_blocks
from chord_editor.ui.sheet_drag import MIME
from chord_editor.ui.lyric_row import LyricRow
from chord_editor.domain.metadata import song_key
from chord_editor.domain.preferences import get_preference
from chord_editor.ui.export_preview import ExportPreview
from chord_editor.ui.print_layout import ExportOptions, PrintLayout


class EditorTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        # Tests never write to the user's recent-song settings.
        cls.app.setOrganizationName("ChordEditorTests")
        cls.app.setApplicationName("ChordEditorTests")


    def setUp(self):
        self.window = EditorSession("[G]Sing")


    def tearDown(self):
        self.window.dirty = False
        self.window.close()
        self.window.deleteLater()

    def assert_eventually(self, condition: Callable[[], bool], message: str) -> None:
        elapsed = QElapsedTimer()
        elapsed.start()
        while not condition() and elapsed.elapsed() < 2000:
            QTest.qWait(10)
        self.assertTrue(condition(), f"{message} (timeout: 2 seconds)")


    def test_section_cards_can_be_renamed_and_undo_restores_header(self):
        self.window.load_document("{title: Example}\n{comment: Verse 1}\n[G]Sing\n{comment: Chorus}\n[D]Again")
        sheet = self.window.scroll.widget()
        self.assertEqual(len(sheet.findChildren(QFrame, "sectionCard")), 2)
        header = sheet.findChildren(QLineEdit, "sectionHeader")[0]
        header.setText("Tag")
        header.editingFinished.emit()
        self.assertIn("{comment: Tag}", chordpro.dumps(self.window.song))
        self.window.undo()
        self.assertIn("{comment: Verse 1}", chordpro.dumps(self.window.song))


    def test_block_add_line_stays_before_next_section_and_is_editable(self):
        self.window.load_document("{comment: Verse 1}\nSing\n{comment: Chorus}\nAgain")
        sheet = self.window.scroll.widget()
        sheet.insert_line(section_blocks(self.window.song)[0].insert_index)
        blocks = section_blocks(self.window.song)
        self.assertEqual(len(blocks[0].rows), 2)
        self.assertEqual(len(blocks[1].rows), 1)
        self.assertEqual(len(self.window.scroll.widget().findChildren(LyricLineWidget)), 3)


    def test_custom_section_header_survives_mode_switch(self):
        self.window.load_document("{comment: Verse 1}\n[G]Sing")
        header = self.window.scroll.widget().findChild(QLineEdit, "sectionHeader")
        header.setText("Final Chorus")
        header.editingFinished.emit()
        self.window.source_toggle.click()
        self.assertIn("{comment: Final Chorus}", self.window.source.toPlainText())
        self.window.source_toggle.click()
        self.assertEqual(section_blocks(self.window.song)[0].name, "Final Chorus")


    def test_visual_source_visual_keeps_character_anchors(self):
        self.window.load_document("[G]Glo[D]ria")
        self.window.song.lines[0].replace_text("Oh Gloria")
        self.window.visual_changed()
        self.window.source_toggle.click()
        self.assertTrue(self.window.source_toggle.isChecked())
        self.assertEqual(self.window.source.toPlainText(), "Oh [G]Glo[D]ria")
        self.window.source.setPlainText("[C]Glo[F]ria")
        self.window.source_toggle.click()
        self.assertFalse(self.window.source_toggle.isChecked())
        self.assertEqual(chordpro.dumps(self.window.song), "[C]Glo[F]ria")


    def test_source_sync_does_not_replace_visual_edits_with_stale_source(self):
        self.window.load_document("[G]Sing")
        self.window.song.lines[0].replace_text("Sing now")
        self.window.visual_changed()
        self.window.apply_source()
        self.assertEqual(self.window.song.lines[0].text, "Sing now")


    def test_invalid_source_is_retained_and_blocks_switch(self):
        self.window.load_document("[G]Sing")
        self.window.source_toggle.click()
        self.window.source.setPlainText("[Cm")
        before = chordpro.dumps(self.window.song)
        with patch.object(QMessageBox, "warning"):
            self.window.source_toggle.click()
        self.assertEqual(self.window.editor_views.currentIndex(), 1)
        self.assertTrue(self.window.source_toggle.isChecked())
        self.assertEqual(self.window.source.toPlainText(), "[Cm")
        self.assertEqual(chordpro.dumps(self.window.song), before)

    def test_source_edits_auto_apply_without_losing_cursor_or_undo(self):
        self.window.load_document("{key: C}\n[C]Sing")
        self.window.source_toggle.click()
        self.window.source.selectAll()
        QTest.keyClicks(self.window.source, "{key: G}")
        QTest.keyClick(self.window.source, Qt.Key.Key_Return)
        QTest.keyClicks(self.window.source, "[G]Sing")
        cursor = self.window.source.textCursor().position()
        self.assertTrue(self.window.source_timer.isActive())
        self.assert_eventually(lambda: chordpro.dumps(self.window.song) == "{key: G}\n[G]Sing",
                               "Source edits did not automatically update the song")
        self.assertEqual(chordpro.dumps(self.window.song), "{key: G}\n[G]Sing")
        self.assertEqual(self.window.toolbar.key_field.text(), "G")
        self.assertEqual(self.window.source.textCursor().position(), cursor)
        self.assertTrue(self.window.source.document().isUndoAvailable())
        self.assertNotIn("apply", self.window.editor_actions)

    def test_incomplete_source_reports_inline_and_recovers_automatically(self):
        self.window.load_document("[C]Sing")
        self.window.source_toggle.click()
        self.window.source.setPlainText("[G")
        with patch.object(QMessageBox, "warning") as warning:
            self.assert_eventually(lambda: not self.window.source_error.isHidden(),
                                   "Malformed source did not produce an inline error")
        warning.assert_not_called()
        self.assertEqual(chordpro.dumps(self.window.song), "[C]Sing")
        self.assertFalse(self.window.source_error.isHidden())
        self.assertEqual(self.window.source.toPlainText(), "[G")
        self.window.source.setPlainText("[G]Sing")
        self.assert_eventually(lambda: chordpro.dumps(self.window.song) == "[G]Sing",
                               "Corrected source did not automatically update the song")
        self.assertEqual(chordpro.dumps(self.window.song), "[G]Sing")
        self.assertTrue(self.window.source_error.isHidden())


    def test_undo_restores_deleted_chord_positions(self):
        self.window.load_document("[G]Glo[D]ria")
        self.window.song.lines[0].replace_text("")
        self.window.visual_changed()
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), "[G]Glo[D]ria")
        self.window.redo()
        self.assertEqual(chordpro.dumps(self.window.song), "[G][D]")


    def test_keyboard_edit_and_undo_restore_original_chord_anchors(self):
        self.window.load_document("[G]Glo[D]ria")
        self.window.show()
        self.window.activateWindow()
        self.app.processEvents()
        editor = self.window.findChild(LyricLineWidget).editor
        editor.setFocus()
        editor.selectAll()
        QTest.keyClicks(editor, "Sing")
        self.assertEqual(self.window.song.lines[0].text, "Sing")
        # One model edit per keystroke; undo all four changes.
        for _ in range(4):
            target = self.window.findChild(LyricLineWidget).editor
            target.setFocus()
            QTest.keyClick(target, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
            self.app.processEvents()
        self.assertEqual(chordpro.dumps(self.window.song), "[G]Glo[D]ria")

    def test_empty_chord_lane_reveals_on_hover_and_click_adds_anchor(self):
        self.window.load_document("{comment: Verse 1}\nSing together")
        self.window.show()
        self.app.processEvents()
        row = self.window.findChild(LyricLineWidget)
        QTest.mouseMove(self.window, QPoint(2, 2))
        QTest.mouseMove(row.editor, QPoint(30, 12))
        self.assert_eventually(lambda: row.lane.get_reveal() > 0.9,
                               "Hover did not reveal the chord lane")
        self.assertGreater(row.lane.get_reveal(), 0.9)
        self.assertEqual(row.lane.height(), 29)
        QTest.mouseClick(row.lane, Qt.MouseButton.LeftButton, pos=QPoint(row.editor.anchor_x(0), 10))
        QTest.keyClicks(row.lane.inline_editor, "D")
        QTest.keyClick(row.lane.inline_editor, Qt.Key.Key_Return)
        self.assertEqual(chordpro.dumps(self.window.song), "{comment: Verse 1}\n[D]Sing together")
        self.assertEqual(row.lane.get_reveal(), 0.0)
        self.assertTrue(self.window.dirty)

    def test_chord_hover_edit_and_drop_preview_keep_lyric_positions_fixed(self):
        self.window.load_document("{comment: Verse}\nSing together\nAnother line\n[G]Last line")
        self.window.show()
        self.app.processEvents()
        sheet = self.window.scroll.widget()
        rows = [row.lyric for row in sheet.line_rows.values()]
        def positions():
            return [row.editor.mapTo(sheet, QPoint()).y() for row in rows]
        original = positions()
        for row in rows:
            QTest.mouseMove(row.lane, QPoint(row.editor.anchor_x(2), 12))
            QTest.qWait(180)
            self.assertEqual(positions(), original)
        row = rows[0]
        row.lane.edit_chord(None, 2)
        self.app.processEvents()
        self.assertEqual(positions(), original)
        row.lane.finish_edit(False)
        row.lane.show_drop_anchor(3)
        self.app.processEvents()
        self.assertEqual(positions(), original)
        row.lane.show_drop_anchor(None)
        QTest.mouseMove(self.window, QPoint(2, 2))
        QTest.qWait(180)
        self.assertEqual(positions(), original)

    def test_box_selection_then_reordering_and_undo_keep_chords(self):
        self.window.load_document("{comment: Verse}\n[G]First\n[D]Second\nThird")
        self.window.show()
        self.app.processEvents()
        sheet = self.window.scroll.widget()
        first = sheet.row_rect(sheet.line_rows[1])
        second = sheet.row_rect(sheet.line_rows[2])
        QTest.mousePress(sheet, Qt.MouseButton.LeftButton, pos=QPoint(8, first.top()))
        QTest.mouseMove(sheet, QPoint(first.left() + 100, second.bottom()))
        QTest.mouseRelease(sheet, Qt.MouseButton.LeftButton, pos=QPoint(first.left() + 100, second.bottom()))
        self.assertEqual(sheet.selection, {1, 2})
        self.assertTrue(sheet.reorder("lines", sorted(sheet.selection), 4))
        self.assertEqual(chordpro.dumps(self.window.song), "{comment: Verse}\nThird\n[G]First\n[D]Second")
        self.app.processEvents()
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), "{comment: Verse}\n[G]First\n[D]Second\nThird")

    def test_section_reordering_is_undoable(self):
        original = "{comment: Verse}\n[G]First\n{comment: Chorus}\n[D]Again"
        self.window.load_document(original)
        sheet = self.window.scroll.widget()
        self.assertTrue(sheet.reorder("section", [2], 0))
        self.app.processEvents()
        self.assertEqual(chordpro.dumps(self.window.song), "{comment: Chorus}\n[D]Again\n{comment: Verse}\n[G]First")
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), original)

    def test_drop_event_moves_a_lyric_with_its_chord(self):
        self.window.load_document("{comment: Verse}\n[G]First\n[D]Second")
        self.window.show()
        self.app.processEvents()
        sheet = self.window.scroll.widget()
        target = sheet.row_rect(sheet.line_rows[2]).bottomLeft() + QPoint(40, 3)
        mime = QMimeData()
        mime.setData(MIME, json.dumps({"sheet": sheet.drag_token, "kind": "lines", "indices": [1]}).encode())
        enter = QDragEnterEvent(target, Qt.DropAction.MoveAction, mime,
                                Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        self.app.sendEvent(sheet, enter)
        self.assertTrue(enter.isAccepted())
        drop = QDropEvent(QPointF(target), Qt.DropAction.MoveAction, mime,
                          Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
        self.app.sendEvent(sheet, drop)
        self.assertTrue(drop.isAccepted())
        self.app.processEvents()
        self.assertEqual(chordpro.dumps(self.window.song), "{comment: Verse}\n[D]Second\n[G]First")

    def test_hover_highlights_clicked_anchor_without_changing_text_selection(self):
        self.window.load_document("Gloriaaaa")
        self.window.show()
        self.app.processEvents()
        row = self.window.findChild(LyricLineWidget)
        row.editor.setFocus()
        self.app.processEvents()
        row.editor.setSelection(0, 2)
        cursor = row.editor.cursorPosition()
        row.lane.set_reveal(1.0)
        x = row.editor.anchor_x(4)
        QTest.mouseMove(row.lane, QPoint(x, 10))
        self.assertEqual(row.editor.anchor_preview, 4)
        self.assertEqual(row.editor.selectedText(), "Gl")
        self.assertEqual(row.editor.cursorPosition(), cursor)
        QTest.mouseClick(row.lane, Qt.MouseButton.LeftButton, pos=QPoint(x, 10))
        QTest.keyClicks(row.lane.inline_editor, "D")
        QTest.keyClick(row.lane.inline_editor, Qt.Key.Key_Return)
        self.assertEqual(self.window.song.lines[0].chords[0].offset, 4)
        self.assertEqual(row.editor.anchor_preview, 4)
        self.assertEqual(self.window.song.lines[0].text, "Gloriaaaa")

    def test_editable_key_round_trips_source_and_undo(self):
        self.window.load_document("{title: Test}\n{key: G}\n[G]Sing")
        self.assertEqual(self.window.toolbar.key_field.text(), "G")
        self.window.toolbar.key_field.setText("Bb")
        self.window.toolbar.key_field.editingFinished.emit()
        self.assertEqual(song_key(self.window.song), "Bb")
        self.assertTrue(self.window.dirty)
        self.window.undo()
        self.assertEqual(self.window.toolbar.key_field.text(), "G")
        self.window.source_toggle.click()
        self.window.source.setPlainText("{title: Test}\n{key: Am}\n[Am]Sing")
        self.window.source_toggle.click()
        self.assertEqual(self.window.toolbar.key_field.text(), "Am")

    def test_enter_changes_g_flat_key_without_replacing_sheet_or_chords(self):
        original = "{key: Gb}\n[Gb][Db]Glo[Bb]ria"
        self.window.load_document(original)
        other = EditorSession("{key: C}\n[C]Other")
        self.addCleanup(other.deleteLater)
        self.window.show()
        self.window.activateWindow()
        self.app.processEvents()
        sheet = self.window.scroll.widget()
        field = self.window.toolbar.key_field
        QTest.mouseClick(field, Qt.MouseButton.LeftButton)
        field.selectAll()
        QTest.keyClicks(field, "E")
        QTest.keyClick(field, Qt.Key.Key_Return)
        self.app.processEvents()
        self.assertEqual(chordpro.dumps(self.window.song), original.replace("Gb}", "E}"))
        self.assertIs(self.window.scroll.widget(), sheet)
        self.assertTrue(field.hasFocus())
        self.assertEqual(len(self.window.history), 1)
        self.assertTrue(self.window.dirty)
        self.assertEqual(song_key(other.song), "C")
        self.assertFalse(other.dirty)
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), original)
        self.window.redo()
        self.assertEqual(song_key(self.window.song), "E")
        self.window.source_toggle.click()
        self.assertIn("{key: E}", self.window.source.toPlainText())

    def test_section_divider_requires_hold_and_targets_whole_section(self):
        original = "{comment: Verse}\n[G]First\n{comment: Chorus}\n[D]Again"
        self.window.load_document(original)
        self.window.show()
        self.app.processEvents()
        sheet = self.window.scroll.widget()
        divider = sheet.section_dividers[2]
        QTest.mouseClick(divider, Qt.MouseButton.LeftButton)
        QTest.qWait(330)
        self.assertIsNone(sheet.moving_section)
        QTest.mousePress(divider, Qt.MouseButton.LeftButton)
        self.assertFalse(divider.dragging)
        # Timer delivery can be delayed on CI; wait for the actual transition.
        self.assert_eventually(lambda: divider.dragging, "Section drag did not start")
        self.assertEqual(sheet.moving_section, 2)
        first = sheet.section_dividers[0]
        target = divider.mapFromGlobal(first.mapToGlobal(first.rect().center()))
        QTest.mouseMove(divider, target)
        QTest.mouseRelease(divider, Qt.MouseButton.LeftButton, pos=target)
        self.app.processEvents()
        self.assertEqual(chordpro.dumps(self.window.song), "{comment: Chorus}\n[D]Again\n{comment: Verse}\n[G]First")
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), original)

    def test_section_hold_tolerates_pointer_movement_and_escape_cancels(self):
        original = "{comment: Verse}\n[G]First\n{comment: Chorus}\n[D]Again"
        self.window.load_document(original)
        self.window.show()
        self.app.processEvents()
        sheet = self.window.scroll.widget()
        divider = sheet.section_dividers[2]
        QTest.mousePress(divider, Qt.MouseButton.LeftButton, pos=QPoint(30, 10))
        QTest.mouseMove(divider, QPoint(50, 10))
        self.assert_eventually(lambda: divider.dragging, "Section drag did not start")
        self.assertEqual(sheet.moving_section, 2)
        QTest.keyClick(divider, Qt.Key.Key_Escape)
        QTest.mouseRelease(divider, Qt.MouseButton.LeftButton)
        self.assertIsNone(sheet.moving_section)
        self.assertFalse(divider.dragging)
        self.assertEqual(chordpro.dumps(self.window.song), original)

    def test_hover_plus_inserts_below_and_keeps_chords(self):
        self.window.load_document("{comment: Verse}\n[G]First\n[D]Second")
        self.window.show()
        self.app.processEvents()
        row = self.window.scroll.widget().line_rows[1]
        QTest.mouseMove(self.window, QPoint(2, 2))
        self.assertTrue(row.add_button.isHidden())
        QTest.mouseMove(row.lyric.editor, QPoint(20, 10))
        self.app.processEvents()
        self.assertTrue(row.add_button.isHidden())
        QTest.mouseMove(row.gutter, QPoint(8, row.height() - 8))
        self.app.processEvents()
        self.assertFalse(row.add_button.isHidden())
        plus_y = row.add_button.mapToGlobal(row.add_button.rect().center()).y()
        text_bottom = row.lyric.editor.mapToGlobal(row.lyric.editor.rect().bottomLeft()).y()
        next_row = self.window.scroll.widget().line_rows[2]
        next_text_top = next_row.lyric.editor.mapToGlobal(QPoint()).y()
        self.assertGreater(plus_y, text_bottom)
        self.assertLess(plus_y, next_text_top)
        self.assertLessEqual(abs(plus_y - (text_bottom + next_text_top) / 2), 1)
        row.add_button.click()
        self.assertEqual(chordpro.dumps(self.window.song), "{comment: Verse}\n[G]First\n\n[D]Second")
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), "{comment: Verse}\n[G]First\n[D]Second")

    def test_insertion_is_centered_between_visible_lines_after_resize(self):
        for lyrics in ("We do\nBut do you", "[G]We do\n[D]But do you", "[G]\n[D]But do you"):
            with self.subTest(lyrics=lyrics):
                self.window.load_document("{comment: Verse}\n" + lyrics)
                self.window.show()
                for width in (700, 900):
                    self.window.resize(width, 650)
                    self.app.processEvents()
                    sheet = self.window.scroll.widget()
                    row, following = sheet.line_rows.values()
                    row.position_insert_control(row.gutter.height() - 1)
                    row.show_insert_controls(True)
                    bottom = row.visible_line().mapToGlobal(row.visible_line().rect().bottomLeft()).y()
                    top = following.visible_line().mapToGlobal(QPoint()).y()
                    center = row.add_button.mapToGlobal(row.add_button.rect().center()).y()
                    self.assertLessEqual(abs(center - (bottom + top) / 2), 1)
                    self.assertTrue(row.gutter.rect().contains(row.add_button.geometry()))
                QTest.mouseClick(row.add_button, Qt.MouseButton.LeftButton)
                self.assertEqual(len(self.window.scroll.widget().line_rows), 3)
                self.window.undo()
                self.assertEqual(len(self.window.scroll.widget().line_rows), 2)

    def test_line_hover_minus_removes_only_its_line_and_supports_undo(self):
        original = "{comment: Verse}\n[G]First\n[D]Second"
        self.window.load_document(original)
        self.window.show()
        self.window.activateWindow()
        self.app.processEvents()
        sheet = self.window.scroll.widget()
        row = sheet.line_rows[1]
        # Send hover transitions directly: offscreen cursor state survives other windows.
        self.app.sendEvent(row, QEvent(QEvent.Type.Leave))
        self.assertTrue(row.remove_button.isHidden())
        width = row.lyric.editor.width()
        self.app.sendEvent(row, QEnterEvent(QPointF(10, 10), QPointF(10, 10),
                                             QPointF(row.mapToGlobal(QPoint(10, 10)))))
        self.app.processEvents()
        self.assertTrue(row.remove_button.isVisible())
        self.assertEqual(row.remove_button.toolTip(), "Remove line")
        self.assertEqual(row.lyric.editor.width(), width)
        self.assertEqual(row.lyric.editor.contextMenuPolicy(), Qt.ContextMenuPolicy.NoContextMenu)
        event = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, QPoint(10, 10),
                                  row.lyric.editor.mapToGlobal(QPoint(10, 10)))
        with patch.object(sheet, "show_section_menu") as section_menu:
            self.app.sendEvent(row.lyric.editor, event)
        section_menu.assert_called_once()
        self.assertFalse(hasattr(row, "remove_menu"))
        sheet.selection = {2}
        sheet.update_selection()
        self.app.sendEvent(row.remove_button, QEnterEvent(QPointF(5, 5), QPointF(5, 5),
                                                        QPointF(row.remove_button.mapToGlobal(QPoint(5, 5)))))
        self.assertTrue(row.property("remove_hover"))
        self.assertFalse(sheet.line_rows[2].property("remove_hover"))
        self.assertEqual(sheet.selection, {2})
        self.app.sendEvent(row.remove_button, QEvent(QEvent.Type.Leave))
        self.assertFalse(row.property("remove_hover"))
        self.assertTrue(sheet.line_rows[2].property("selected"))
        self.app.sendEvent(row.remove_button, QEnterEvent(QPointF(5, 5), QPointF(5, 5),
                                                        QPointF(row.remove_button.mapToGlobal(QPoint(5, 5)))))
        self.app.sendEvent(row, QEvent(QEvent.Type.Leave))
        self.assertFalse(row.property("remove_hover"))
        row.remove_button.click()
        self.assertEqual(chordpro.dumps(self.window.song), "{comment: Verse}\n[D]Second")
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), original)

    def test_empty_section_hover_control_can_add_first_line(self):
        self.window.load_document("{comment: Chorus}")
        empty = self.window.scroll.widget().findChild(LyricRow)
        self.assertIsNone(empty.lyric)
        empty.add_button.click()
        self.assertEqual(chordpro.dumps(self.window.song), "{comment: Chorus}\n")
        self.assertEqual(len(self.window.scroll.widget().line_rows), 1)

    def test_first_row_has_insertion_above_its_lyrics(self):
        self.window.load_document("{comment: Verse}\n[G]First\n[D]Second")
        self.window.show()
        self.app.processEvents()
        row = self.window.scroll.widget().line_rows[1]
        QTest.mouseMove(row.gutter, QPoint(8, 8))
        self.app.processEvents()
        self.assertTrue(row.insert_above)
        self.assertFalse(row.add_button.isHidden())
        self.assertEqual(len(row.gutter.findChildren(type(row.add_button))), 1)
        QTest.mouseMove(row.gutter, QPoint(8, row.height() - 8))
        self.app.processEvents()
        self.assertFalse(row.insert_above)
        self.assertEqual(len(row.gutter.findChildren(type(row.add_button))), 1)
        QTest.mouseMove(row.gutter, QPoint(8, 8))
        row.add_button.click()
        self.assertEqual(chordpro.dumps(self.window.song), "{comment: Verse}\n\n[G]First\n[D]Second")
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), "{comment: Verse}\n[G]First\n[D]Second")

    def test_transpose_buttons_update_key_and_support_undo(self):
        original = "{key: C}\n[C]Sing with [G/B]joy"
        self.window.load_document(original)
        control = self.window.toolbar.transpose_control
        control.plus_button.click()
        self.assertEqual(song_key(self.window.song), "Db")
        self.assertIn("[Ab/C]joy", chordpro.dumps(self.window.song))
        self.assertEqual(len(self.window.history), 1)
        control.minus_button.click()
        self.assertEqual(song_key(self.window.song), "C")
        self.window.undo()
        self.assertEqual(song_key(self.window.song), "Db")
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), original)

    def test_transpose_into_f_uses_b_flat_from_toolbar(self):
        original = "{key: E}\n[E]Sing with [A]joy"
        self.window.load_document(original)
        self.window.toolbar.transpose_control.plus_button.click()
        self.assertEqual(self.window.toolbar.key_field.text(), "F")
        self.assertEqual(chordpro.dumps(self.window.song), "{key: F}\n[F]Sing with [Bb]joy")
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), original)

    def test_font_choice_applies_to_editor_export_and_saved_source(self):
        self.window.load_document("{comment: Verse}\n[C]Sing")
        selector = self.window.toolbar.font_selector
        selector.setCurrentText("Noto Serif")
        selector.activated.emit(selector.currentIndex())
        self.window.show()
        self.app.processEvents()
        self.assertEqual(get_preference(self.window.song, "font"), "Noto Serif")
        editor = self.window.findChild(LyricLineWidget).editor
        self.assertEqual(editor.font().family(), "Noto Serif")
        layout = PrintLayout(self.window.song, ExportOptions())
        self.assertEqual(layout.fonts["lyric"].family(), "Noto Serif")
        restored = chordpro.loads(chordpro.dumps(self.window.song))
        self.assertEqual(get_preference(restored, "font"), "Noto Serif")
        self.window.undo()
        self.assertEqual(self.window.toolbar.font_selector.currentText(), "System default")

    def test_section_hover_minus_removes_whole_section_and_is_undoable(self):
        original = "{title: Test}\n{key: G}\n{start_of_verse: Verse 1}\n[G]First[D]line\n{end_of_verse}\n{comment: Chorus}\n[C]Again"
        self.window.load_document(original)
        self.window.show()
        self.app.processEvents()
        sheet = self.window.scroll.widget()
        card = sheet.section_cards[0][1]
        self.app.sendEvent(card, QEvent(QEvent.Type.Leave))
        self.assertTrue(card.remove_button.isHidden())
        header = card.findChild(QLineEdit, "sectionHeader")
        width = header.width()
        self.app.sendEvent(card, QEnterEvent(QPointF(10, 10), QPointF(10, 10),
                                              QPointF(card.mapToGlobal(QPoint(10, 10)))))
        self.app.processEvents()
        self.assertTrue(card.remove_button.isVisible())
        self.assertEqual(card.remove_button.toolTip(), "Remove section")
        self.assertEqual(header.width(), width)
        self.assertEqual(header.contextMenuPolicy(), Qt.ContextMenuPolicy.NoContextMenu)
        positions = [row.lyric.editor.mapTo(sheet, QPoint()) for row in sheet.line_rows.values()]
        self.app.sendEvent(card.remove_button, QEnterEvent(QPointF(5, 5), QPointF(5, 5),
                                                         QPointF(card.remove_button.mapToGlobal(QPoint(5, 5)))))
        self.assertTrue(card.property("remove_hover"))
        self.assertFalse(sheet.section_cards[1][1].property("remove_hover"))
        self.assertEqual([row.lyric.editor.mapTo(sheet, QPoint()) for row in sheet.line_rows.values()], positions)
        self.app.sendEvent(card.remove_button, QEvent(QEvent.Type.Leave))
        self.assertFalse(card.property("remove_hover"))
        self.app.sendEvent(card.remove_button, QEnterEvent(QPointF(5, 5), QPointF(5, 5),
                                                         QPointF(card.remove_button.mapToGlobal(QPoint(5, 5)))))
        self.app.sendEvent(card, QEvent(QEvent.Type.Leave))
        self.assertFalse(card.property("remove_hover"))
        card.remove_button.click()
        self.assertEqual(chordpro.dumps(self.window.song), "{title: Test}\n{key: G}\n{comment: Chorus}\n[C]Again")
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), original)

    def test_unheaded_section_can_be_removed_without_removing_song_metadata(self):
        original = "{title: Test}\n{key: G}\n[G]First\n{comment: Chorus}\n[C]Again"
        self.window.load_document(original)
        self.window.scroll.widget().section_cards[0][1].remove_button.click()
        self.assertEqual(chordpro.dumps(self.window.song), "{title: Test}\n{key: G}\n{comment: Chorus}\n[C]Again")
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), original)

    def test_remove_button_commits_chord_draft_on_other_line(self):
        self.window.load_document("[G]First\n[D]Second")
        self.window.show()
        self.app.processEvents()
        sheet = self.window.scroll.widget()
        lane = sheet.line_rows[0].lyric.lane
        lane.edit_chord(lane.line.chords[0])
        lane.inline_editor.setText("Cm7")
        sheet.line_rows[1].remove_button.click()
        self.assertEqual(chordpro.dumps(self.window.song), "[Cm7]First")
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), "[Cm7]First\n[D]Second")

    def test_chord_field_grows_to_fit_its_text(self):
        self.window.load_document("[G]Sing")
        self.window.show()
        self.app.processEvents()
        lane = self.window.findChild(LyricLineWidget).lane
        lane.edit_chord(lane.line.chords[0])
        field = lane.inline_editor
        self.assertLess(field.width(), 60)
        original_width = field.width()
        field.setText("Cmaj7/G#")
        self.assertGreater(field.width(), original_width)
        self.assertGreaterEqual(field.width(), field.fontMetrics().horizontalAdvance(field.text()) + 12)
        field.setText("D")
        self.assertEqual(field.width(), original_width)
        lane.finish_edit(False)

    def test_section_drag_escape_cancels_even_when_lyric_has_focus(self):
        original = "{comment: Verse}\n[G]First\n{comment: Chorus}\n[D]Again"
        self.window.load_document(original)
        self.window.show()
        self.window.activateWindow()
        self.app.processEvents()
        sheet = self.window.scroll.widget()
        divider = sheet.section_dividers[2]
        QTest.mousePress(divider, Qt.MouseButton.LeftButton)
        self.assert_eventually(lambda: divider.dragging, "Section drag did not start")
        self.assertTrue(sheet.drop_indicator.isHidden())
        editor = sheet.line_rows[1].lyric.editor
        editor.setFocus()
        QTest.keyClick(editor, Qt.Key.Key_Escape)
        self.assertFalse(divider.dragging)
        self.assertIsNone(sheet.moving_section)
        self.assertFalse(sheet.section_escape.isEnabled())
        QTest.mouseRelease(divider, Qt.MouseButton.LeftButton)
        self.assertEqual(chordpro.dumps(self.window.song), original)

    def test_export_preferences_are_kept_when_returning_to_editor(self):
        self.window.load_document("[C]Sing")
        def change_settings(dialog):
            dialog.columns.buttons[2].click()
            dialog.orientation.buttons["landscape"].click()
            dialog.scale.setValue(130)
            dialog.include_chords.setChecked(False)
            dialog.include_key.setChecked(False)
            dialog.text_weight.setCurrentIndex(dialog.text_weight.findData("light"))
            return 0
        with patch("chord_editor.ui.editor_session.ExportPreview.exec", change_settings):
            self.window.open_export_preview()
        self.assertTrue(self.window.dirty)
        reopened = chordpro.loads(chordpro.dumps(self.window.song))
        dialog = ExportPreview(reopened)
        self.assertEqual(dialog.options(), ExportOptions(2, 130, False, "landscape", include_key=False, text_weight="light"))
        self.assertFalse(dialog.options_modified)
        dialog.close()

    def test_export_font_shares_song_setting_and_is_undoable_and_session_local(self):
        other = EditorSession("[G]Other")
        self.addCleanup(other.close)
        self.window.load_document("[C]Sing")
        def change_font(dialog):
            self.assertEqual(dialog.font_selector.currentText(), "System default")
            dialog.font_selector.setCurrentText("Lato")
            return 0
        with patch("chord_editor.ui.editor_session.ExportPreview.exec", change_font):
            self.window.open_export_preview()
        self.assertTrue(self.window.dirty)
        self.assertEqual(self.window.toolbar.font_selector.currentText(), "Lato")
        self.assertEqual(self.window.findChild(LyricLineWidget).editor.font().family(), "Lato")
        restored = chordpro.loads(chordpro.dumps(self.window.song))
        self.assertEqual(get_preference(restored, "font"), "Lato")
        self.assertEqual(other.toolbar.font_selector.currentText(), "System default")
        self.assertFalse(other.dirty)
        dialog = ExportPreview(restored)
        self.addCleanup(dialog.close)
        self.assertEqual(dialog.font_selector.currentText(), "Lato")
        self.window.undo()
        self.assertEqual(self.window.toolbar.font_selector.currentText(), "System default")
        self.window.redo()
        self.assertEqual(self.window.toolbar.font_selector.currentText(), "Lato")



    def test_existing_chord_hover_uses_saved_anchor_when_beside_same_anchor_chord(self):
        self.window.load_document("[Cmaj7][D]Gloriaaaa")
        self.window.show()
        self.app.processEvents()
        row = self.window.findChild(LyricLineWidget)
        button = row.lane.buttons[1]
        self.assertGreater(button.x(), row.lane.buttons[0].geometry().right())
        self.assertEqual(button.y(), row.lane.buttons[0].y())
        for x in (2, button.width() - 3):
            QTest.mouseMove(button, QPoint(x, 10))
            self.app.processEvents()
            self.assertEqual(row.editor.anchor_preview, 0)
            self.assertIs(row.lane._hover_chord, button.chord)
        QTest.mouseMove(row.editor, QPoint(150, 10))
        self.assertIsNone(row.lane._hover_chord)
        self.assertIsNone(row.editor.anchor_preview)

    def test_enharmonic_button_switches_key_chords_and_undo(self):
        original = "{key: F#}\n[F#/A#]Sing [C#/E#]again"
        self.window.load_document(original)
        button = self.window.toolbar.enharmonic_button
        self.assertEqual(button.accessibleName(), "Enharmonic: sharp")
        button.click()
        self.assertEqual(button.accessibleName(), "Enharmonic: flat")
        self.assertEqual(self.window.toolbar.key_field.text(), "Gb")
        self.assertEqual(chordpro.dumps(self.window.song), "{key: Gb}\n[Gb/Bb]Sing [Db/F]again")
        button.click()
        self.assertEqual(chordpro.dumps(self.window.song), original)
        self.window.undo()
        self.assertEqual(self.window.toolbar.key_field.text(), "Gb")

    def test_unset_key_disables_transpose_and_shows_toast(self):
        self.window.load_document("[C]Sing")
        self.window.show()
        self.app.processEvents()
        control = self.window.toolbar.transpose_control
        self.assertFalse(control.plus_button.isEnabled())
        self.assertFalse(control.minus_button.isEnabled())
        before = chordpro.dumps(self.window.song)
        control.blocker.click()
        self.assertTrue(self.window.toast.isVisible())
        self.assertEqual(chordpro.dumps(self.window.song), before)
        self.window.transpose_by(1)
        self.assertEqual(chordpro.dumps(self.window.song), before)
        self.window.toolbar.key_field.setText("C")
        self.window.change_key()
        self.assertTrue(control.plus_button.isEnabled())
        control.plus_button.click()
        self.assertEqual(song_key(self.window.song), "Db")
        self.window.toast.show_message("Saved", duration=50)
        self.assert_eventually(self.window.toast.isHidden, "Toast did not dismiss automatically")
        self.assertTrue(self.window.toast.isHidden())

    def test_inline_chord_edit_cancel_remove_and_undo(self):
        self.window.load_document("[G]Sing")
        self.window.show()
        self.window.activateWindow()
        self.app.processEvents()
        lane = self.window.findChild(LyricLineWidget).lane
        QTest.mouseClick(lane.buttons[0], Qt.MouseButton.LeftButton)
        field = lane.inline_editor
        self.assertIsNotNone(field)
        QTest.keyClicks(field, "Cm7/G")
        QTest.keyClick(field, Qt.Key.Key_Escape)
        self.assertEqual(chordpro.dumps(self.window.song), "[G]Sing")
        QTest.mouseClick(lane.buttons[0], Qt.MouseButton.LeftButton)
        field = lane.inline_editor
        QTest.keyClicks(field, "Cm7/G")
        QTest.keyClick(field, Qt.Key.Key_Return)
        self.assertEqual(chordpro.dumps(self.window.song), "[Cm7/G]Sing")
        QTest.mouseClick(lane.buttons[0], Qt.MouseButton.LeftButton)
        lane.inline_editor.clear()
        QTest.keyClick(lane.inline_editor, Qt.Key.Key_Return)
        self.assertEqual(chordpro.dumps(self.window.song), "Sing")
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), "[Cm7/G]Sing")

    def test_chord_entry_tab_commits_and_skips_to_words_without_losing_chords(self):
        self.window.load_document("Sing   [D]along now")
        self.window.show()
        self.window.activateWindow()
        self.app.processEvents()
        lane = self.window.findChild(LyricLineWidget).lane
        lane.edit_chord(None, 1)
        QTest.keyClicks(lane.inline_editor, "Am")
        QTest.keyClick(lane.inline_editor, Qt.Key.Key_Tab)
        self.app.processEvents()
        self.assertEqual(lane._edited_offset, 7)
        self.assertTrue(lane.inline_editor.hasFocus())
        self.assertEqual(lane.editor.anchor_preview, 7)
        self.assertTrue(self.window.dirty)
        self.assertEqual(chordpro.dumps(self.window.song), "S[Am]ing   [D]along now")
        QTest.keyClicks(lane.inline_editor, "G")
        QTest.keyClick(lane.inline_editor, Qt.Key.Key_Tab)
        self.assertEqual(lane._edited_offset, 13)
        self.assertEqual(chordpro.dumps(self.window.song), "S[Am]ing   [D][G]along now")
        QTest.keyClick(lane.inline_editor, Qt.Key.Key_Backtab)
        self.assertEqual(lane._edited_offset, 7)
        QTest.keyClick(lane.inline_editor, Qt.Key.Key_Tab, Qt.KeyboardModifier.ShiftModifier)
        self.assertEqual(lane._edited_offset, 0)
        QTest.keyClick(lane.inline_editor, Qt.Key.Key_Escape)
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), "S[Am]ing   [D]along now")
        self.window.redo()
        self.assertEqual(chordpro.dumps(self.window.song), "S[Am]ing   [D][G]along now")
        self.window.source_toggle.click()
        self.assertEqual(self.window.source.toPlainText(), "S[Am]ing   [D][G]along now")

    def test_chord_entry_arrows_step_characters_and_preserve_graphemes(self):
        self.window.load_document("e\u0301\U0001f600 hi")
        self.window.show()
        self.window.activateWindow()
        self.app.processEvents()
        lane = self.window.findChild(LyricLineWidget).lane
        lane.edit_chord(None, 0)
        QTest.keyClick(lane.inline_editor, Qt.Key.Key_Left)
        self.assertEqual(lane._edited_offset, 0)
        for expected in (2, 3, 4, 5, 6):
            QTest.keyClick(lane.inline_editor, Qt.Key.Key_Right)
            self.assertEqual(lane._edited_offset, expected)
        field = lane.inline_editor
        QTest.keyClicks(field, "C")
        QTest.keyClick(field, Qt.Key.Key_Right)
        self.assertIs(lane.inline_editor, field)
        self.assertEqual(field.text(), "C")
        QTest.keyClick(field, Qt.Key.Key_Left)
        self.assertEqual(lane._edited_offset, 5)
        QTest.keyClicks(lane.inline_editor, "G")
        QTest.keyClick(lane.inline_editor, Qt.Key.Key_Left)
        self.assertEqual(lane._edited_offset, 4)
        self.assertEqual(chordpro.dumps(self.window.song), "e\u0301\U0001f600 h[G]i[C]")
        QTest.keyClick(lane.inline_editor, Qt.Key.Key_Escape)
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), "e\u0301\U0001f600 hi[C]")

    def test_chord_navigation_empty_drafts_do_not_change_song_or_other_sessions(self):
        other = EditorSession("[D]Other")
        self.addCleanup(other.close)
        self.window.load_document("A word")
        lane = self.window.findChild(LyricLineWidget).lane
        lane.edit_chord(None, 0)
        QTest.keyClick(lane.inline_editor, Qt.Key.Key_Tab)
        QTest.keyClick(lane.inline_editor, Qt.Key.Key_Right)
        self.assertFalse(self.window.dirty)
        self.assertEqual(chordpro.dumps(self.window.song), "A word")
        self.assertEqual(chordpro.dumps(other.song), "[D]Other")
        self.assertFalse(other.dirty)
        lane.finish_edit(False)

    def test_hold_chord_moves_to_another_line_and_undo_restores(self):
        original = "{comment: Verse}\n[G]First\nSing again"
        self.window.load_document(original)
        self.window.show()
        self.window.activateWindow()
        self.app.processEvents()
        sheet = self.window.scroll.widget()
        source = sheet.line_rows[1].lyric
        target = sheet.line_rows[2].lyric
        button = source.lane.buttons[0]
        QTest.mousePress(button, Qt.MouseButton.LeftButton)
        self.assert_eventually(lambda: sheet.moving_chord is not None, "Chord drag did not start")
        self.assertIsNotNone(sheet.moving_chord)
        self.assertIsNone(source.lane.inline_editor)
        self.assertTrue(sheet.chord_ghost.isVisible())
        self.assertEqual(sheet.chord_ghost.text(), "G")
        ghost_start = sheet.chord_ghost.pos()
        point = target.editor.mapToGlobal(QPoint(target.editor.anchor_x(5), 10))
        relative = button.mapFromGlobal(point)
        QTest.mouseMove(button, relative)
        self.assertEqual(target.editor.anchor_preview, 5)
        self.assertNotEqual(sheet.chord_ghost.pos(), ghost_start)
        QTest.mouseRelease(button, Qt.MouseButton.LeftButton, pos=relative)
        self.app.processEvents()
        self.assertEqual(chordpro.dumps(self.window.song), "{comment: Verse}\nFirst\nSing [G]again")
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), original)

    def test_inline_chord_commits_when_clicking_lyrics(self):
        self.window.load_document("[G]Sing")
        self.window.show()
        self.window.activateWindow()
        self.app.processEvents()
        row = self.window.findChild(LyricLineWidget)
        QTest.mouseClick(row.lane.buttons[0], Qt.MouseButton.LeftButton)
        QTest.keyClicks(row.lane.inline_editor, "F#m")
        QTest.mouseClick(row.editor, Qt.MouseButton.LeftButton)
        self.app.processEvents()
        self.assertEqual(chordpro.dumps(self.window.song), "[F#m]Sing")
        self.assertIsNone(row.lane.inline_editor)

    def test_save_commits_inline_chord_without_needing_enter(self):
        from pathlib import Path
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "song.cho"
            self.window.load_document("[G]Sing", path)
            self.window.show()
            self.window.activateWindow()
            self.app.processEvents()
            lane = self.window.findChild(LyricLineWidget).lane
            QTest.mouseClick(lane.buttons[0], Qt.MouseButton.LeftButton)
            QTest.keyClicks(lane.inline_editor, "Dm7/G")
            self.assertTrue(self.window.save_song())
            self.assertEqual(path.read_text(encoding="utf-8"), "[Dm7/G]Sing")
            self.assertFalse(self.window.dirty)

    def test_escape_cancels_chord_drag_without_opening_inline_editor(self):
        original = "[G]First\nSecond"
        self.window.load_document(original)
        self.window.show()
        self.window.activateWindow()
        self.app.processEvents()
        sheet = self.window.scroll.widget()
        lane = sheet.line_rows[0].lyric.lane
        button = lane.buttons[0]
        QTest.mousePress(button, Qt.MouseButton.LeftButton)
        self.assert_eventually(lambda: sheet.moving_chord is not None, "Chord drag did not start")
        self.assertIsNotNone(sheet.moving_chord)
        QTest.keyClick(button, Qt.Key.Key_Escape)
        QTest.mouseRelease(button, Qt.MouseButton.LeftButton)
        self.assertIsNone(sheet.moving_chord)
        self.assertTrue(sheet.chord_ghost.isHidden())
        self.assertIsNone(lane.inline_editor)
        self.assertEqual(chordpro.dumps(self.window.song), original)

    def test_anchor_geometry_matches_native_caret_for_shaped_text(self):
        self.window.load_document("AV fi caf\u00e9 e\u0301 \U0001f600 good")
        self.window.show()
        self.app.processEvents()
        editor = self.window.findChild(LyricLineWidget).editor
        editor.setCursorPosition(0)
        expected = [editor.anchor_x(i) for i in range(len(editor.text()) + 1)]
        for offset, x in enumerate(expected):
            editor.setCursorPosition(editor.utf16_offset(editor.text(), offset))
            self.assertAlmostEqual(x, editor.cursorRect().left() + 5, delta=1)

    def test_anchor_highlight_skips_spaces_and_preserves_whole_graphemes(self):
        self.window.load_document("The world e\u0301  ")
        editor = self.window.findChild(LyricLineWidget).editor
        self.assertEqual(editor.preview_span(3), (4, 5))
        self.assertEqual(editor.preview_span(9), (10, 12))
        self.assertEqual(editor.preview_span(11), (10, 12))
        self.assertEqual(editor.preview_span(14), (10, 12))
        editor.setText("   ")
        self.assertIsNone(editor.preview_span(1))

    def test_enharmonic_neutral_icon_remains_disabled(self):
        self.window.load_document("{key: C}\n[C]Sing")
        button = self.window.toolbar.enharmonic_button
        self.assertFalse(button.isEnabled())
        self.assertEqual(button.accessibleName(), "Enharmonic: natural")
        self.assertEqual(button.toolTip(), "Enharmonic")

    def test_section_boundary_buttons_insert_before_between_after_and_undo(self):
        original = "{title: Test}\n{comment: Verse}\n[G]First\n{comment: Chorus}\n[D]Again"
        for position in range(3):
            with self.subTest(position=position):
                self.window.load_document(original)
                self.window.show()
                self.app.processEvents()
                sheet = self.window.scroll.widget()
                self.assertEqual(len(sheet.section_insertions), 3)
                index, divider = sheet.section_insertions[position]
                before = list(self.window.song.lines)
                divider.insert_button.click()
                self.assertEqual(self.window.song.lines[:index] + self.window.song.lines[index + 2:], before)
                self.assertEqual(self.window.song.lines[index].source, "{comment: New section}")
                page = self.window.scroll.widget()
                self.assertEqual(len(page.section_insertions), 4)
                header = next(card.findChild(QLineEdit, "sectionHeader") for block, card in page.section_cards
                              if block.header_index == index)
                self.assertEqual(header.selectedText(), "New section")
                QTest.keyClicks(header, "Bridge")
                QTest.keyClick(header, Qt.Key.Key_Return)
                self.assertEqual(self.window.song.lines[index].source, "{comment: Bridge}")
                self.window.undo()
                self.window.undo()
                self.assertEqual(chordpro.dumps(self.window.song), original)

    def test_section_boundary_insertion_commits_inline_chord_draft(self):
        self.window.load_document("{comment: Verse}\n[G]Sing")
        sheet = self.window.scroll.widget()
        lane = sheet.line_rows[1].lyric.lane
        lane.edit_chord(lane.line.chords[0])
        lane.inline_editor.setText("Cm7")
        sheet.end_divider.insert_button.click()
        self.assertEqual(chordpro.dumps(self.window.song), "{comment: Verse}\n[Cm7]Sing\n{comment: New section}\n")
        self.window.undo()
        self.assertEqual(chordpro.dumps(self.window.song), "{comment: Verse}\n[Cm7]Sing")

    def test_empty_song_has_a_section_insertion_control(self):
        self.window.load_document("{title: Empty}")
        sheet = self.window.scroll.widget()
        self.assertEqual(len(sheet.section_insertions), 1)
        sheet.end_divider.insert_button.click()
        self.assertEqual(chordpro.dumps(self.window.song), "{title: Empty}\n{comment: New section}\n")

    def test_performance_instruction_stays_out_of_lyrics_and_renders_in_export(self):
        from PySide6.QtWidgets import QLabel
        self.window.load_document('{comment: BRIDGE}\n[G(4)]Original [F2]words [C]together\n{comment_italic: (To Ch.2)}')
        note = self.window.findChild(QLabel, 'performanceNote')
        self.assertIsNotNone(note)
        self.assertEqual(note.text(), '(To Ch.2)')
        self.assertEqual(note.textFormat(), Qt.TextFormat.PlainText)
        self.assertEqual(len(self.window.findChildren(LyricLineWidget)), 1)
        self.assertEqual(len(section_blocks(self.window.song)), 1)
        layout = PrintLayout(self.window.song, ExportOptions())
        rows = [row for page in layout.pages for _, _, row in page]
        instructions = [row for row in rows if row.kind == 'instruction']
        self.assertEqual([row.text for row in instructions], ['(To Ch.2)'])
        self.assertTrue(layout.fonts['instruction'].italic())
        self.assertEqual([symbol for row in rows for _, symbol in row.chords], ['G(4)', 'F2', 'C'])
        self.window.source_toggle.click()
        self.assertIn('{comment_italic: (To Ch.2)}', self.window.source.toPlainText())
        self.window.source_toggle.click()
        self.assertEqual(self.window.findChild(QLabel, 'performanceNote').text(), '(To Ch.2)')

    def test_imported_instruction_as_normal_text_is_editable_and_undoable(self):
        self.window.load_document('{comment: BRIDGE}\n[G]Original words\n(To Ch.2)')
        self.window.show()
        self.window.activateWindow()
        self.app.processEvents()
        widgets = self.window.findChildren(LyricLineWidget)
        self.assertEqual(len(widgets), 2)
        editor = widgets[1].editor
        self.assertFalse(editor.isReadOnly())
        editor.setFocus()
        QTest.keyClick(editor, Qt.Key.Key_End)
        QTest.keyClicks(editor, '!')
        self.assertEqual(self.window.song.lines[2].text, '(To Ch.2)!')
        QTest.keyClick(editor, Qt.Key.Key_Z, Qt.KeyboardModifier.ControlModifier)
        self.assertEqual(self.window.song.lines[2].text, '(To Ch.2)')
        layout = PrintLayout(self.window.song, ExportOptions())
        notes = [row for page in layout.pages for _, _, row in page if row.text == '(To Ch.2)']
        self.assertEqual(len(notes), 1)
        self.assertEqual(notes[0].kind, 'lyric')
        self.assertEqual(notes[0].chords, [])
        source = chordpro.dumps(self.window.song)
        self.assertNotIn('comment_italic', source)
        self.assertEqual(chordpro.loads(source), self.window.song)
