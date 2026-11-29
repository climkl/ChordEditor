"""Compact song presentation with editable titles and section cards."""

from uuid import uuid4

from PySide6.QtCore import QPoint, QRect, QTimer, Qt, Signal
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (
    QCompleter, QFrame, QHBoxLayout, QLabel, QMenu,
    QRubberBand, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from chord_editor.domain.document import Directive, LyricLine, Song
from chord_editor.domain.sections import directive_parts, renamed_header, section_blocks
from chord_editor.domain.reordering import move_chord, move_lines, move_section, remove_section
from chord_editor.ui.lyric_line import AnchoredTextEdit
from chord_editor.ui.sheet_drag import read_move, start_move
from chord_editor.ui.lyric_row import LyricRow
from chord_editor.ui.section_divider import SectionDivider
from chord_editor.ui.fonts import font_family


class SongSheet(QWidget):
    changed = Signal()
    structure_changed = Signal()
    undo_requested = Signal()
    redo_requested = Signal()

    def __init__(self, song: Song):
        super().__init__()
        self.song = song
        family = font_family(song)
        self.setFont(QFont(family))
        # Explicit family rules survive the application's font-size stylesheet.
        escaped_family = family.replace("\\", "\\\\").replace('"', '\\"')
        self.setStyleSheet('QLineEdit#lyricText, QLineEdit#sectionHeader, QLineEdit#songTitle, QPushButton#chord '
                          + '{ font-family: "' + escaped_family + '"; }')
        self.drag_token = uuid4().hex
        self.reorder_timer = QTimer(self)
        self.reorder_timer.setSingleShot(True)
        self.reorder_timer.timeout.connect(self.structure_changed.emit)
        self.selection: set[int] = set()
        self.selected_section = None
        self.context_line = None
        self.moving_chord = None
        self.chord_target = None
        self.chord_pointer = QPoint()
        self.chord_ghost = QLabel(self)
        self.chord_ghost.setTextFormat(Qt.TextFormat.PlainText)
        self.chord_ghost.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.chord_ghost.setStyleSheet("color: #145b48; background: rgba(221, 241, 231, 210); "
                                      "border: 1px dashed #438d6a; border-radius: 4px; "
                                      "padding: 3px 8px; font-weight: bold;")
        self.chord_ghost.hide()
        self.chord_scroll_timer = QTimer(self)
        self.chord_scroll_timer.setInterval(35)
        self.chord_scroll_timer.timeout.connect(self.scroll_chord_drag)
        self.line_rows = {}
        self.section_cards = []
        self.section_dividers = {}
        self.moving_section = None
        self.section_pointer = QPoint()
        self.section_scroll_timer = QTimer(self)
        self.section_scroll_timer.setInterval(35)
        self.section_scroll_timer.timeout.connect(self.scroll_section_drag)
        self.setAcceptDrops(True)
        self.rubber_band = QRubberBand(QRubberBand.Shape.Rectangle, self)
        self.rubber_band.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.selection_origin = None
        self.selection_base = set()
        self.drop_indicator = QFrame(self)
        self.drop_indicator.setStyleSheet("background: #438d6a; border: 0;")
        self.drop_indicator.hide()
        self.setObjectName("songPage")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(30, 24, 30, 40)
        outer.setSpacing(16)
        content = QWidget()
        content.setMaximumWidth(880)
        content.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Maximum)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(16)
        title = AnchoredTextEdit(self.song_title())
        title.setObjectName("songTitle")
        title.setPlaceholderText("Song title")
        title.setFixedHeight(44)
        title.editingFinished.connect(lambda: self.rename_title(title.text()))
        self.connect_history(title)
        layout.addWidget(title)
        for block in section_blocks(song):
            # Blank separator lines remain in the source but don't create empty cards.
            if block.header_index is None and all(isinstance(row, LyricLine) and not row.text and not row.chords
                                                  for _, row in block.rows):
                continue
            if block.header_index is not None:
                divider = SectionDivider(block.name)
                self.section_dividers[block.header_index] = divider
                divider.drag_started.connect(lambda point, pos=block.header_index: self.begin_section_drag(pos, point))
                divider.drag_moved.connect(self.update_section_drag)
                divider.drag_finished.connect(self.finish_section_drag)
                divider.drag_cancelled.connect(self.cancel_section_drag)
                layout.addWidget(divider)
            card = QFrame()
            card.setObjectName("sectionCard")
            self.section_cards.append((block, card))
            card_layout = QVBoxLayout(card)
            card_layout.setContentsMargins(16, 10, 16, 10)
            card_layout.setSpacing(2)
            header_row = QHBoxLayout()
            header = AnchoredTextEdit(block.name)
            header.setObjectName("sectionHeader")
            header.setPlaceholderText("Verse, Chorus, Tag…")
            header.setFixedHeight(32)
            completer = QCompleter(["Verse 1", "Verse 2", "Verse 3", "Chorus", "Pre-Chorus", "Bridge", "Tag", "Intro", "Outro"], header)
            completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            header.setCompleter(completer)
            header.editingFinished.connect(lambda field=header, item=block: self.rename_section(item, field))
            self.connect_history(header)
            header_row.addWidget(header, 1)
            count = sum(isinstance(row, LyricLine) and bool(row.text or row.chords) for _, row in block.rows)
            label = QLabel(f"{count} {'line' if count == 1 else 'lines'}")
            label.setObjectName("lineCount")
            header_row.addWidget(label)
            card_layout.addLayout(header_row)
            if block.header_index is not None:
                for target in (card, header, self.section_dividers[block.header_index]):
                    target.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
                    target.customContextMenuRequested.connect(
                        lambda point, widget=target, item=block:
                        self.show_section_menu(item.header_index, item.name, widget, point))
            first_line_index = next((index for index, line in block.rows if isinstance(line, LyricLine)), None)
            for index, line in block.rows:
                if isinstance(line, LyricLine):
                    row_frame = LyricRow(line, first=index == first_line_index)
                    self.line_rows[index] = row_frame
                    grip = row_frame.handle
                    grip.drag_requested.connect(lambda pos=index, handle=grip: self.drag_lines(pos, handle))
                    widget = row_frame.lyric
                    widget.changed.connect(self.changed.emit)
                    widget.lane.chord_drag_started.connect(lambda chord, point, source=line: self.begin_chord_drag(source, chord, point))
                    widget.lane.chord_drag_moved.connect(self.update_chord_drag)
                    widget.lane.chord_drag_finished.connect(self.finish_chord_drag)
                    widget.lane.chord_drag_cancelled.connect(self.cancel_chord_drag)
                    self.connect_history(widget)
                    row_frame.add_requested.connect(lambda pos=index: self.insert_line(pos + 1))
                    row_frame.add_above_requested.connect(lambda pos=index: self.insert_line(pos))
                    row_frame.select_requested.connect(lambda pos=index: self.select_line(pos))
                    row_frame.remove_requested.connect(lambda pos=index: self.remove_selected_line(pos))
                    card_layout.addWidget(row_frame)
                else:
                    label = QLabel(line.source)
                    label.setTextFormat(Qt.TextFormat.PlainText)
                    label.setObjectName("sheetHint")
                    card_layout.addWidget(label)
            if not any(isinstance(line, LyricLine) for _, line in block.rows):
                empty = LyricRow()
                empty.add_requested.connect(lambda pos=block.insert_index: self.insert_line(pos))
                card_layout.addWidget(empty)
            layout.addWidget(card)
        if not section_blocks(song):
            layout.addWidget(QLabel("Add a section to start writing your song."))
        content_row = QHBoxLayout()
        content_row.setContentsMargins(0, 0, 0, 0)
        content_row.addWidget(content, 1)
        content_row.addStretch()
        outer.addLayout(content_row)
        outer.addStretch()

    def row_rect(self, widget):
        return QRect(widget.mapTo(self, QPoint()), widget.size())

    def select_line(self, index):
        self.selected_section = None
        self.context_line = index
        self.selection = {index}
        self.update_selection()
        self.update_section_selection()

    def update_section_selection(self):
        for block, card in self.section_cards:
            card.setProperty("section_selected", block.header_index is not None and block.header_index == self.selected_section)
            card.style().unpolish(card)
            card.style().polish(card)
            card.update()

    def show_section_menu(self, index, name, widget, point):
        self.selection.clear()
        self.context_line = None
        self.selected_section = index
        self.update_selection()
        self.update_section_selection()
        menu = QMenu(self)
        menu.addAction(f'Remove section "{name}"', lambda: self.remove_selected_section(index))
        menu.aboutToHide.connect(menu.deleteLater)
        self.section_menu = menu
        menu.popup(widget.mapToGlobal(point))

    def remove_selected_line(self, index):
        if index in self.selection:
            self.remove_line(index)

    def remove_selected_section(self, index):
        if self.selected_section == index:
            remove_section(self.song, index)
            self.changed.emit()
            self.structure_changed.emit()

    def begin_section_drag(self, index, global_point):
        self.moving_section = index
        for block, card in self.section_cards:
            card.setProperty("moving", block.header_index == index)
            card.style().unpolish(card)
            card.style().polish(card)
        self.section_scroll_timer.start()
        self.update_section_drag(global_point)

    def update_section_drag(self, global_point):
        if self.moving_section is None:
            return
        self.section_pointer = global_point
        _, y = self.drop_position(self.mapFromGlobal(global_point), "section")
        self.drop_indicator.setGeometry(30, y - 1, min(880, self.width() - 60), 3)
        self.drop_indicator.show()
        self.drop_indicator.raise_()

    def scroll_section_drag(self):
        parent = self.parentWidget()
        while parent and not isinstance(parent, QScrollArea):
            parent = parent.parentWidget()
        if parent:
            viewport = parent.viewport()
            point = viewport.mapFromGlobal(self.section_pointer)
            delta = -14 if point.y() < 32 else 14 if point.y() > viewport.height() - 32 else 0
            if delta:
                bar = parent.verticalScrollBar()
                bar.setValue(bar.value() + delta)
                self.update_section_drag(self.section_pointer)

    def cancel_section_drag(self):
        self.section_scroll_timer.stop()
        self.moving_section = None
        self.drop_indicator.hide()
        for _, card in self.section_cards:
            card.setProperty("moving", False)
            card.style().unpolish(card)
            card.style().polish(card)
            card.update()

    def finish_section_drag(self, global_point):
        index = self.moving_section
        point = self.mapFromGlobal(global_point)
        target, _ = self.drop_position(point, "section")
        self.cancel_section_drag()
        if index is not None and 0 <= point.x() <= self.width():
            self.reorder("section", [index], target)

    def update_selection(self):
        for index, row in self.line_rows.items():
            contextual = index == self.context_line
            row.setProperty("selected", index in self.selection and not contextual)
            row.setProperty("context_target", contextual)
            row.lyric.editor.context_target = contextual
            row.lyric.editor.update()
            row.style().unpolish(row)
            row.style().polish(row)
            row.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.selected_section = None
            self.context_line = None
            self.update_section_selection()
            self.selection_origin = event.position().toPoint()
            self.selection_base = self.selection.copy() if event.modifiers() & Qt.KeyboardModifier.ControlModifier else set()
            self.selection = self.selection_base.copy()
            self.update_selection()
            self.rubber_band.setGeometry(QRect(self.selection_origin, self.selection_origin))
            self.rubber_band.show()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self.selection_origin is not None:
            rect = QRect(self.selection_origin, event.position().toPoint()).normalized()
            self.rubber_band.setGeometry(rect)
            self.selection = self.selection_base | {index for index, row in self.line_rows.items()
                                                    if rect.intersects(self.row_rect(row))}
            self.update_selection()
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self.selection_origin = None
        self.rubber_band.hide()
        super().mouseReleaseEvent(event)

    def drag_lines(self, index, handle):
        self.selected_section = None
        self.context_line = None
        self.update_section_selection()
        if index not in self.selection:
            self.selection = {index}
        self.update_selection()
        start_move(handle, self.drag_token, "lines", sorted(self.selection))

    def begin_chord_drag(self, source, chord, global_point):
        self.moving_chord = (source, chord)
        self.chord_ghost.setText(chord.symbol)
        self.chord_ghost.setFont(self.font())
        self.chord_ghost.adjustSize()
        self.chord_ghost.show()
        self.chord_ghost.raise_()
        self.selection.clear()
        self.context_line = self.selected_section = None
        self.update_selection()
        self.update_section_selection()
        self.chord_scroll_timer.start()
        self.update_chord_drag(global_point)

    def find_chord_target(self, global_point):
        point = self.mapFromGlobal(global_point)
        for row in self.line_rows.values():
            rect = self.row_rect(row)
            lyric = row.lyric
            x = lyric.editor.mapFromGlobal(global_point).x()
            if rect.top() <= point.y() <= rect.bottom() and 0 <= x <= lyric.editor.width():
                return lyric.lane, lyric.lane.anchor_at(x)
        return None

    def update_chord_drag(self, global_point):
        if self.moving_chord is None:
            return
        self.chord_pointer = global_point
        point = self.mapFromGlobal(global_point) + QPoint(12, 12)
        self.chord_ghost.move(max(0, min(point.x(), self.width() - self.chord_ghost.width())),
                              max(0, min(point.y(), self.height() - self.chord_ghost.height())))
        self.chord_ghost.raise_()
        target = self.find_chord_target(global_point)
        if self.chord_target and (not target or target[0] is not self.chord_target[0]):
            self.chord_target[0].show_drop_anchor(None)
        self.chord_target = target
        if target:
            target[0].show_drop_anchor(target[1])

    def scroll_chord_drag(self):
        parent = self.parentWidget()
        while parent and not isinstance(parent, QScrollArea):
            parent = parent.parentWidget()
        if parent:
            point = parent.viewport().mapFromGlobal(self.chord_pointer)
            delta = -14 if point.y() < 32 else 14 if point.y() > parent.viewport().height() - 32 else 0
            if delta:
                bar = parent.verticalScrollBar()
                bar.setValue(bar.value() + delta)
                self.update_chord_drag(self.chord_pointer)

    def cancel_chord_drag(self):
        self.chord_ghost.hide()
        self.chord_scroll_timer.stop()
        if self.chord_target:
            self.chord_target[0].show_drop_anchor(None)
        self.chord_target = None
        self.moving_chord = None

    def finish_chord_drag(self, global_point):
        moving = self.moving_chord
        target = self.find_chord_target(global_point)
        self.cancel_chord_drag()
        if moving and target and move_chord(moving[0], target[0].line, moving[1], target[1]):
            self.changed.emit()
            self.reorder_timer.start(0)

    def drop_position(self, point, kind):
        if kind == "section":
            boundaries = [(index, self.row_rect(divider).center().y())
                          for index, divider in self.section_dividers.items()]
            if self.section_cards:
                boundaries.append((len(self.song.lines), self.row_rect(self.section_cards[-1][1]).bottom() + 4))
            return min(boundaries, key=lambda item: abs(point.y() - item[1])) if boundaries else (len(self.song.lines), point.y())
        for block, card in self.section_cards:
            card_rect = self.row_rect(card)
            if point.y() < card_rect.top():
                index = block.header_index if block.header_index is not None else block.insert_index
                return index, card_rect.top()
            if point.y() <= card_rect.bottom():
                for index, _ in block.rows:
                    row = self.line_rows.get(index)
                    if row is not None and point.y() < self.row_rect(row).center().y():
                        return index, self.row_rect(row).top()
                last = [self.line_rows[index] for index, _ in block.rows if index in self.line_rows]
                return block.insert_index, self.row_rect(last[-1]).bottom() + 2 if last else card_rect.bottom() - 20
        return len(self.song.lines), self.row_rect(self.section_cards[-1][1]).bottom() + 4 if self.section_cards else point.y()

    def dragEnterEvent(self, event):
        if read_move(event.mimeData(), self.drag_token):
            event.setDropAction(Qt.DropAction.MoveAction)
            event.accept()

    def dragMoveEvent(self, event):
        payload = read_move(event.mimeData(), self.drag_token)
        if payload:
            _, y = self.drop_position(event.position().toPoint(), payload["kind"])
            self.drop_indicator.setGeometry(30, y, min(880, self.width() - 60), 2)
            self.drop_indicator.show()
            self.drop_indicator.raise_()
            event.setDropAction(Qt.DropAction.MoveAction)
            event.accept()

    def dragLeaveEvent(self, event):
        self.drop_indicator.hide()
        event.accept()

    def dropEvent(self, event):
        self.drop_indicator.hide()
        payload = read_move(event.mimeData(), self.drag_token)
        if payload:
            target, _ = self.drop_position(event.position().toPoint(), payload["kind"])
            if self.reorder(payload["kind"], payload["indices"], target):
                event.setDropAction(Qt.DropAction.MoveAction)
                event.accept()

    def reorder(self, kind, indices, target):
        if kind == "lines":
            changed = move_lines(self.song, indices, target)
        elif kind == "section" and len(indices) == 1:
            changed = move_section(self.song, indices[0], target)
        else:
            return False
        if changed:
            self.changed.emit()
            # Finish the drop event before replacing its source widgets.
            self.reorder_timer.start(0)
        return changed

    def connect_history(self, widget):
        widget.undo_requested.connect(self.undo_requested.emit)
        widget.redo_requested.connect(self.redo_requested.emit)

    def song_title(self):
        for line in self.song.lines:
            if isinstance(line, Directive):
                parts = directive_parts(line.source)
                if parts and parts[0] in ("title", "t"):
                    return parts[1]
        return ""

    @staticmethod
    def valid_name(name):
        return bool(name.strip()) and not any(char in name for char in "{}\n\r")

    def rename_title(self, name):
        if not self.valid_name(name) or name.strip() == self.song_title():
            return
        for line in self.song.lines:
            parts = directive_parts(line.source) if isinstance(line, Directive) else None
            if parts and parts[0] in ("title", "t"):
                line.source = f"{{{parts[0]}: {name.strip()}}}"
                self.changed.emit()
                return
        self.song.lines.insert(0, Directive(f"{{title: {name.strip()}}}"))
        self.changed.emit()
        self.structure_changed.emit()

    def rename_section(self, block, field):
        name = field.text().strip()
        if not self.valid_name(name):
            field.setText(block.name)
            return
        if name == block.name:
            return
        if block.header_index is None:
            index = block.rows[0][0] if block.rows else block.insert_index
            self.song.lines.insert(index, Directive(f"{{comment: {name}}}"))
            self.changed.emit()
            self.structure_changed.emit()
        else:
            line = self.song.lines[block.header_index]
            line.source = renamed_header(line.source, name)
            block.name = name
            self.changed.emit()

    def insert_line(self, index):
        self.song.lines.insert(index, LyricLine())
        self.changed.emit()
        self.structure_changed.emit()

    def remove_line(self, index):
        self.song.lines.pop(index)
        self.changed.emit()
        self.structure_changed.emit()

