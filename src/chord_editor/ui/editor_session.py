"""One independent song session: editing, history, source view, and saving."""

from pathlib import Path
from dataclasses import asdict
import logging

from PySide6.QtCore import QSignalBlocker, Signal, QTimer, Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QFileDialog, QLabel, QMessageBox, QPlainTextEdit, QScrollArea, QStackedWidget, QVBoxLayout, QWidget

from chord_editor.domain.document import Directive, LyricLine, Song
from chord_editor.domain.sections import directive_parts, insert_section, section_blocks
from chord_editor.domain.metadata import normalize_key, set_song_key, song_key
from chord_editor.domain.preferences import set_preference
from chord_editor.domain.enharmonic import enharmonic_target, respell_song
from chord_editor.domain.transposition import transpose_song
from chord_editor.domain.smart_apply import plan_smart_apply
from chord_editor.services import chordpro, song_files
from chord_editor.ui.editor_toolbar import EditorToolbar
from chord_editor.ui.icons import toolbar_icon
from chord_editor.ui.song_sheet import SongSheet
from chord_editor.ui.export_preview import ExportPreview
from chord_editor.ui.fonts import selected_font
from chord_editor.ui.toast import Toast
from chord_editor.ui.lyric_line import ChordLane


class EditorSession(QWidget):
    title_changed = Signal()
    file_saved = Signal(object)

    def __init__(self, source: str, path: Path | None = None, *, imported=False):
        super().__init__()
        self.path = path
        self.dirty = False
        self.song = Song([LyricLine()])
        self.history: list[str] = []
        self.future: list[str] = []
        self.snapshot = ''
        self.editor_views = QStackedWidget()
        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.source = QPlainTextEdit()
        self.source.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.source.setStyleSheet('font-family: Consolas, monospace; font-size: 15px; padding: 16px;')
        self.source_error = QLabel()
        self.source_error.setObjectName("sourceError")
        self.source_error.setTextFormat(Qt.TextFormat.PlainText)
        self.source_error.setWordWrap(True)
        self.source_error.hide()
        source_page = QWidget()
        source_layout = QVBoxLayout(source_page)
        source_layout.setContentsMargins(0, 0, 0, 0)
        source_layout.setSpacing(0)
        source_layout.addWidget(self.source, 1)
        source_layout.addWidget(self.source_error)
        self.editor_views.addWidget(self.scroll)
        self.editor_views.addWidget(source_page)
        self.source_timer = QTimer(self)
        self.source_timer.setSingleShot(True)
        self.source_timer.setInterval(200)
        self.source_timer.timeout.connect(self.apply_source)
        self.create_actions()
        self.toolbar = EditorToolbar(self.editor_actions)
        self.source_toggle = self.toolbar.source_toggle
        self.toolbar.key_field.editingFinished.connect(self.change_key)
        self.toolbar.key_field.undo_requested.connect(self.undo)
        self.toolbar.key_field.redo_requested.connect(self.redo)
        self.toolbar.transpose_control.requested.connect(self.transpose_by)
        self.toolbar.transpose_control.unavailable.connect(lambda: self.show_toast("Set the song key before transposing."))
        self.toolbar.enharmonic_button.clicked.connect(self.switch_enharmonic)
        self.toolbar.font_selector.activated.connect(self.change_font)
        self.source_toggle.toggled.connect(lambda checked: self.editor_views.setCurrentIndex(1 if checked else 0))
        self.layout_root = QVBoxLayout(self)
        self.layout_root.setContentsMargins(0, 0, 0, 0)
        self.layout_root.setSpacing(0)
        self.layout_root.addWidget(self.toolbar)
        self.layout_root.addWidget(self.editor_views, 1)
        self.toast = Toast(self)
        self.source.textChanged.connect(self.source_changed)
        self.editor_views.currentChanged.connect(self.change_view)
        self.load_document(source, path)
        if imported:
            self.mark_dirty()

    def create_actions(self):
        self.editor_actions = {}
        for key, label, callback, shortcut in (
            ('save', 'Save song (Ctrl+S)', self.save_song, QKeySequence.StandardKey.Save),
            ('save_as', 'Save song as… (Ctrl+Shift+S)', lambda: self.save_song(save_as=True), QKeySequence.StandardKey.SaveAs),
            ('undo', 'Undo (Ctrl+Z)', self.undo, QKeySequence.StandardKey.Undo),
            ('redo', 'Redo (Ctrl+Shift+Z)', self.redo, QKeySequence('Ctrl+Shift+Z')),
            ('export', 'Preview / Export PDF', self.open_export_preview, None),
        ):
            action = QAction(label, self)
            action.setToolTip(label)
            action.triggered.connect(callback)
            if shortcut:
                action.setShortcut(shortcut)
                action.setShortcutContext(Qt.ShortcutContext.WidgetWithChildrenShortcut)
            self.addAction(action)
            self.editor_actions[key] = action

    def show_toast(self, message):
        self.toast.show_message(message)

    def commit_inline_edits(self):
        sheet = self.scroll.widget()
        if sheet:
            for lane in sheet.findChildren(ChordLane):
                if lane.inline_editor is not None:
                    lane.finish_edit(True)

    def open_export_preview(self):
        self.commit_inline_edits()
        if self.editor_views.currentIndex() == 1 and not self.apply_source():
            return
        dialog = ExportPreview(self.song, self)
        dialog.exec()
        modified, options = dialog.options_modified, dialog.options()
        dialog.refresh_timer.stop()
        dialog.deleteLater()
        if modified:
            set_preference(self.song, "export", asdict(options))
            self.record_change()
            self.render_song()
            if self.editor_views.currentIndex() == 1:
                with QSignalBlocker(self.source):
                    self.source.setPlainText(chordpro.dumps(self.song))

    def display_name(self):
        if self.path:
            return self.path.name
        for line in self.song.lines:
            parts = directive_parts(line.source) if isinstance(line, Directive) else None
            if parts and parts[0] in ('title', 't') and parts[1]:
                return parts[1]
        return 'Untitled song'

    def update_title(self):
        self.title_changed.emit()

    def sync_source_toggle(self):
        source_visible = self.editor_views.currentIndex() == 1
        with QSignalBlocker(self.source_toggle):
            self.source_toggle.setChecked(source_visible)
        self.source_toggle.setToolTip("Return to visual editor" if source_visible else "Show ChordPro source")

    def render_song(self):
        self.sync_key_display()
        with QSignalBlocker(self.toolbar.font_selector):
            self.toolbar.font_selector.setCurrentText(selected_font(self.song))
        position = self.scroll.verticalScrollBar().value()
        page = SongSheet(self.song)
        page.changed.connect(self.visual_changed)
        page.structure_changed.connect(self.render_song)
        page.section_insert_requested.connect(self.insert_section_at)
        page.smart_copy_requested.connect(self.smart_copy_to)
        page.undo_requested.connect(self.undo)
        page.redo_requested.connect(self.redo)
        self.scroll.setWidget(page)
        self.scroll.verticalScrollBar().setValue(position)

    def sync_key_display(self):
        with QSignalBlocker(self.toolbar.key_field):
            self.toolbar.key_field.setText(song_key(self.song))
        try:
            has_key = bool(normalize_key(song_key(self.song)))
        except ValueError:
            has_key = False
        self.toolbar.transpose_control.set_available(has_key)
        target = enharmonic_target(self.song)
        self.toolbar.enharmonic_button.setEnabled(target is not None)
        spelling = "natural" if target is None else "sharp" if target else "flat"
        self.toolbar.enharmonic_button.setIcon(toolbar_icon(spelling))
        self.toolbar.enharmonic_button.setAccessibleName(f"Enharmonic: {spelling}")
        self.toolbar.enharmonic_button.setToolTip("Enharmonic")

    def switch_enharmonic(self):
        if not self.prepare_visual_action():
            return
        target = enharmonic_target(self.song)
        if target is None:
            return
        respell_song(self.song, target)
        self.record_change()
        self.render_song()
        self.show_toast("Enharmonic spelling changed; pitches are unchanged.")

    def change_key(self, checked=False):
        value = self.toolbar.key_field.text()
        logging.getLogger(__name__).info("Applying key input %r (previous key %r)", value, song_key(self.song))
        self.commit_inline_edits()
        if self.editor_views.currentIndex() == 1 and not self.apply_source():
            self.sync_key_display()
            return
        before = chordpro.dumps(self.song)
        line_count = len(self.song.lines)
        try:
            set_song_key(self.song, value)
        except ValueError as error:
            self.sync_key_display()
            QMessageBox.warning(self, "Song key", str(error))
            return
        if chordpro.dumps(self.song) == before:
            self.sync_key_display()
            return
        self.record_change()
        # Updating an existing directive doesn't affect the sheet. Avoid
        # destroying its widgets from the key field's Enter/focus event.
        if len(self.song.lines) == line_count:
            self.sync_key_display()
        else:
            self.render_song()
        if self.editor_views.currentIndex() == 1:
            with QSignalBlocker(self.source):
                self.source.setPlainText(chordpro.dumps(self.song))

        logging.getLogger(__name__).info("Key input applied")

    def change_font(self, index):
        value = self.toolbar.font_selector.currentText()
        if not self.prepare_visual_action():
            with QSignalBlocker(self.toolbar.font_selector):
                self.toolbar.font_selector.setCurrentText(selected_font(self.song))
            return
        if value == selected_font(self.song):
            return
        set_preference(self.song, "font", value)
        self.record_change()
        self.render_song()

    def mark_dirty(self):
        self.dirty = True
        self.update_title()

    def record_change(self):
        current = chordpro.dumps(self.song)
        if current != self.snapshot:
            self.history.append(self.snapshot)
            self.future.clear()
            self.snapshot = current
            self.mark_dirty()

    def visual_changed(self):
        self.record_change()

    def source_changed(self):
        self.mark_dirty()
        if self.editor_views.currentIndex() == 1:
            self.source_timer.start()

    def change_view(self, index):
        if index == 1:
            self.commit_inline_edits()
            with QSignalBlocker(self.source):
                self.source.setPlainText(chordpro.dumps(self.song))
        elif not self.apply_source(force=True):
            with QSignalBlocker(self.editor_views):
                self.editor_views.setCurrentIndex(1)
        self.sync_source_toggle()

    def apply_source(self, checked=False, *, force=False):
        self.source_timer.stop()
        if self.editor_views.currentIndex() == 0 and not force:
            return True
        try:
            song = chordpro.loads(self.source.toPlainText())
        except chordpro.SourceError as error:
            self.source_error.setText(str(error))
            self.source_error.show()
            return False
        self.source_error.clear()
        self.source_error.hide()
        self.song = song
        self.record_change()
        self.render_song()
        return True

    def prepare_visual_action(self):
        self.commit_inline_edits()
        if self.editor_views.currentIndex() == 1:
            if not self.apply_source():
                return False
            with QSignalBlocker(self.editor_views):
                self.editor_views.setCurrentIndex(0)
            self.sync_source_toggle()
        return True

    def add_line(self):
        if self.prepare_visual_action():
            self.song.lines.append(LyricLine())
            self.record_change()
            self.render_song()
            self.scroll.verticalScrollBar().setValue(self.scroll.verticalScrollBar().maximum())

    def insert_section_at(self, index):
        if not self.prepare_visual_action():
            return
        insert_section(self.song, index)
        self.record_change()
        self.render_song()
        for block, card in self.scroll.widget().section_cards:
            if block.header_index == index:
                header = card.findChild(QWidget, "sectionHeader")
                self.scroll.ensureWidgetVisible(header)
                header.setFocus(Qt.FocusReason.MouseFocusReason)
                header.selectAll()
                break

    def smart_copy_to(self, source_index, target_index):
        if not self.prepare_visual_action():
            return
        blocks = section_blocks(self.song)
        if not (0 <= source_index < len(blocks) and 0 <= target_index < len(blocks)) or source_index == target_index:
            return
        source, target = blocks[source_index], blocks[target_index]
        plan = plan_smart_apply(source, target, replace=True)
        if not plan.transfers:
            self.show_toast("No chords to copy to this section's lyrics.")
            return
        if any(isinstance(line, LyricLine) and line.chords for _, line in target.rows):
            result = QMessageBox.warning(
                self, "Replace section chords?",
                f'"{target.name}" already has chords. Replace chords on matched lines with chords from "{source.name}"?',
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.Cancel,
                QMessageBox.StandardButton.Cancel)
            if result != QMessageBox.StandardButton.Yes:
                return
        for transfer in plan.transfers:
            self.song.lines[transfer.line_index].chords = transfer.chords
        self.record_change()
        self.render_song()
        message = f"Copied {plan.chord_count} chords. Drag to adjust; Ctrl+Z to undo."
        if plan.source_lines != plan.target_lines:
            message += " Line counts differ; only paired lines were used."
        self.show_toast(message)

    def transpose_by(self, amount):
        if not self.prepare_visual_action():
            return
        try:
            has_key = bool(normalize_key(song_key(self.song)))
        except ValueError:
            has_key = False
        if not has_key:
            self.show_toast("Set the song key before transposing.")
            return
        if amount:
            transpose_song(self.song, amount)
            self.record_change()
            self.render_song()
            self.show_toast("Transposed up one semitone." if amount > 0 else "Transposed down one semitone.")

    def undo(self):
        if self.editor_views.currentIndex() == 1:
            self.source.undo()
        elif self.history:
            self.future.append(self.snapshot)
            self.restore(self.history.pop())

    def redo(self):
        if self.editor_views.currentIndex() == 1:
            self.source.redo()
        elif self.future:
            self.history.append(self.snapshot)
            self.restore(self.future.pop())

    def restore(self, source):
        self.snapshot = source
        self.song = chordpro.loads(source)
        self.mark_dirty()
        self.render_song()

    def confirm_discard(self):
        self.commit_inline_edits()
        if not self.dirty:
            return True
        result = QMessageBox.question(self, "Unsaved song", f"Save changes to {self.display_name()} before closing?",
                                      QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard |
                                      QMessageBox.StandardButton.Cancel, QMessageBox.StandardButton.Save)
        if result == QMessageBox.StandardButton.Save:
            return self.save_song()
        return result == QMessageBox.StandardButton.Discard

    def load_document(self, source, path=None):
        self.source_timer.stop()
        self.source_error.clear()
        self.source_error.hide()
        self.song = chordpro.loads(source)
        self.snapshot = chordpro.dumps(self.song)
        self.path = path
        self.history.clear()
        self.future.clear()
        self.dirty = False
        with QSignalBlocker(self.source):
            self.source.setPlainText(self.snapshot)
        with QSignalBlocker(self.editor_views):
            self.editor_views.setCurrentIndex(0)
        self.sync_source_toggle()
        self.render_song()
        self.update_title()

    def save_song(self, checked=False, save_as=False):
        self.commit_inline_edits()
        if self.editor_views.currentIndex() == 1 and not self.apply_source():
            return False
        path = self.path
        if save_as or path is None:
            filename, _ = QFileDialog.getSaveFileName(self, "Save song", str(path or "Untitled.cho"), "ChordPro (*.cho)")
            if not filename:
                return False
            path = Path(filename)
            if not path.suffix:
                path = path.with_suffix(".cho")
        try:
            song_files.write_song(path, chordpro.dumps(self.song))
        except OSError as error:
            QMessageBox.warning(self, "Could not save song", str(error))
            return False
        self.path = path
        self.dirty = False
        self.file_saved.emit(path)
        self.update_title()
        self.show_toast(f"Saved {path.name}")
        return True

