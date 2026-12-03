"""An editable lyric line with a clickable, character-anchored chord lane."""

from PySide6.QtCore import QEvent, QTextBoundaryFinder, QEasingCurve, QPoint, Property, QPropertyAnimation, QRectF, QRegularExpression, QTimer, Qt, Signal
from PySide6.QtGui import QKeySequence, QPainter, QPen, QRegularExpressionValidator, QTextLayout
from PySide6.QtWidgets import QLineEdit, QToolButton, QVBoxLayout, QWidget

from chord_editor.domain.document import BarMarker, Chord, LyricLine
from chord_editor.ui.chord_button import ChordButton
from chord_editor.ui.theme import theme_color


class InlineChordEdit(QLineEdit):
    accepted = Signal()
    another_requested = Signal()
    cancelled = Signal()
    undo_requested = Signal()
    redo_requested = Signal()
    navigation_requested = Signal(int, bool)

    def event(self, event):
        # QWidget consumes Tab for focus traversal before keyPressEvent.
        if event.type() == QEvent.Type.KeyPress:
            modifiers = event.modifiers()
            if not modifiers & (Qt.KeyboardModifier.ControlModifier | Qt.KeyboardModifier.AltModifier
                                | Qt.KeyboardModifier.MetaModifier):
                key = event.key()
                if key in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab):
                    backwards = key == Qt.Key.Key_Backtab or bool(modifiers & Qt.KeyboardModifier.ShiftModifier)
                    self.navigation_requested.emit(-1 if backwards else 1, True)
                    return True
                if key in (Qt.Key.Key_Left, Qt.Key.Key_Right) and not modifiers:
                    self.navigation_requested.emit(-1 if key == Qt.Key.Key_Left else 1, False)
                    return True
        return super().event(event)

    def keyPressEvent(self, event):
        if event.matches(QKeySequence.StandardKey.Undo) and not self.isUndoAvailable():
            self.undo_requested.emit()
        elif (event.matches(QKeySequence.StandardKey.Redo)
              or QKeySequence(event.keyCombination()) == QKeySequence("Ctrl+Shift+Z")) and not self.isRedoAvailable():
            self.redo_requested.emit()
        elif event.key() == Qt.Key.Key_Escape:
            self.cancelled.emit()
        elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if event.modifiers() == Qt.KeyboardModifier.ShiftModifier:
                self.another_requested.emit()
            else:
                self.accepted.emit()
        else:
            super().keyPressEvent(event)

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.accepted.emit()


class AnchoredTextEdit(QLineEdit):
    """Route undo through document history so chord anchors are restored too."""

    undo_requested = Signal()
    redo_requested = Signal()
    geometry_changed = Signal()

    def __init__(self, text=""):
        super().__init__(text)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.anchor_preview: int | None = None

    def set_anchor_preview(self, offset):
        self.anchor_preview = offset
        self.update()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.geometry_changed.emit()

    def text_layout(self):
        layout = QTextLayout(self.text(), self.font())
        layout.beginLayout()
        layout.createLine()
        layout.endLayout()
        return layout

    @staticmethod
    def utf16_offset(text, offset):
        return len(text[:offset].encode("utf-16-le")) // 2

    def anchor_x(self, offset):
        layout = self.text_layout()
        current = layout.lineAt(0).cursorToX(self.cursorPosition())[0]
        target = layout.lineAt(0).cursorToX(self.utf16_offset(self.text(), offset))[0]
        # Qt's cursor rectangle includes five pixels to the left of the caret.
        return round(self.cursorRect().left() + 5 + target - current)

    def visible_spans(self):
        text = self.text()
        encoded = text.encode("utf-16-le")
        finder = QTextBoundaryFinder(QTextBoundaryFinder.BoundaryType.Grapheme, text)
        spans = []
        start = 0
        while (end := finder.toNextBoundary()) != -1:
            first = len(encoded[:start * 2].decode("utf-16-le"))
            last = len(encoded[:end * 2].decode("utf-16-le"))
            if text[first:last].strip():
                spans.append((first, last))
            start = end
        return spans

    def preview_span(self, offset):
        spans = self.visible_spans()
        for start, end in spans:
            if offset < end:
                return start, end
        return spans[-1] if spans else None

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.anchor_preview is None:
            return
        span = self.preview_span(self.anchor_preview)
        if span is None:
            return
        x = self.anchor_x(span[0])
        width = max(1, self.anchor_x(span[1]) - x)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = theme_color("#49ae7b")
        color.setAlpha(65)
        painter.setBrush(color)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(x, 3, width, self.height() - 6), 2, 2)
        painter.setPen(QPen(theme_color("#238356"), 2))
        painter.drawLine(int(x), 4, int(x), self.height() - 4)

    def keyPressEvent(self, event):
        if event.matches(QKeySequence.StandardKey.Undo):
            self.undo_requested.emit()
        elif event.matches(QKeySequence.StandardKey.Redo) or QKeySequence(event.keyCombination()) == QKeySequence("Ctrl+Shift+Z"):
            self.redo_requested.emit()
        else:
            super().keyPressEvent(event)

class ChordLane(QWidget):
    changed = Signal()
    undo_requested = Signal()
    redo_requested = Signal()
    lyrics_requested = Signal()
    chord_drag_started = Signal(object, QPoint)
    chord_drag_moved = Signal(QPoint)
    chord_drag_finished = Signal(QPoint)
    chord_drag_cancelled = Signal()

    def __init__(self, line: LyricLine, editor: AnchoredTextEdit):
        super().__init__()
        self.line = line
        self.editor = editor
        self.buttons: list[ChordButton] = []
        self.marker_buttons: list[ChordButton] = []
        self.inline_editor = None
        self._edited_chord = None
        self._insert_after_chord = None
        self.another_button = QToolButton(self)
        self.another_button.setObjectName("insertLine")
        self.another_button.setText("+")
        self.another_button.setFixedSize(22, 23)
        self.another_button.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.another_button.setAccessibleName("Add another chord at the same lyric position")
        self.another_button.setToolTip("Add another chord here (Shift+Enter)")
        self.another_button.clicked.connect(self.add_another_chord)
        self.another_button.hide()
        self._sequence_end = 5
        self._markers = []
        self.append_button = QToolButton(self)
        self.append_button.setObjectName("insertLine")
        self.append_button.setText("+")
        self.append_button.setFixedSize(22, 23)
        self.append_button.setAccessibleName("Add another chord or bar marker")
        self.append_button.setToolTip("Add a chord or type | for a bar marker")
        self.append_button.clicked.connect(lambda: self.edit_chord(None, len(self.line.text), append=True))
        self.lyrics_button = QToolButton(self)
        self.lyrics_button.setObjectName("chordLyrics")
        self.lyrics_button.setText("+ lyrics")
        self.lyrics_button.setFixedSize(68, 23)
        self.lyrics_button.setAccessibleName("Add lyrics to this chord-only line")
        self.lyrics_button.clicked.connect(self.lyrics_requested.emit)
        self._edited_offset = 0
        self._hover_chord = None
        self._drop_anchor = None
        self._reveal = 0.0
        self._hovered = False
        self._editing = False
        self.animation = QPropertyAnimation(self, b"reveal", self)
        self.animation.setDuration(150)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)
        self.setFixedHeight(29)
        self.refresh()

    def get_reveal(self):
        return self._reveal

    def set_reveal(self, value):
        self._reveal = value
        self.update()

    reveal = Property(float, get_reveal, set_reveal)

    def set_hovered(self, hovered):
        self._hovered = hovered
        self.sync_sequence_controls()
        if not hovered and not self._editing:
            self.editor.set_anchor_preview(None)
        self.animation.stop()
        if self._editing:
            return
        if self.line.chords:
            self.set_reveal(0.0)
            return
        self.animation.setStartValue(self._reveal)
        self.animation.setEndValue(1.0 if hovered else 0.0)
        self.animation.start()

    def sync_sequence_controls(self):
        visible = self.line.is_chord_only and self._hovered and not self._editing
        self.append_button.setVisible(visible)
        self.lyrics_button.setVisible(visible)

    def paintEvent(self, event):
        super().paintEvent(event)
        if (not self.line.is_chord_only and self._hover_chord is not None
                and not self._editing and self._drop_anchor is None):
            button = next((item for item in self.buttons if item.chord is self._hover_chord), None)
            if button is not None:
                painter = QPainter(self)
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                painter.setPen(QPen(theme_color("#438d6a"), 1.5, Qt.PenStyle.DotLine))
                span = self.editor.preview_span(self._hover_chord.offset)
                if span is not None:
                    painter.drawLine(button.geometry().center().x(), button.geometry().bottom() + 1,
                                     self.editor.anchor_x(span[0]), self.height() - 1)
                painter.end()

        if not self.line.is_chord_only and not self.line.chords and not self._editing and self._reveal > 0.01:
            offset = self.editor.anchor_preview
            span = self.editor.preview_span(offset if offset is not None else 0)
            x = self.editor.anchor_x(span[0] if span else 0) + 5
            x = max(5, min(x, self.width() - 5))
            painter = QPainter(self)
            painter.setRenderHint(QPainter.RenderHint.Antialiasing)
            painter.setOpacity(self._reveal)
            painter.setPen(QPen(theme_color("#438d6a"), 1.5, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
            y = self.height() - 13
            painter.drawLine(x - 4, y, x + 4, y)
            painter.drawLine(x, y - 4, x, y + 4)


    def refresh(self):
        self.editor.ensurePolished()
        # Lyric rows reserve space below the chords for anchor feedback.
        # Standalone chords instead share a center with the 25px row handle.
        if self.line.is_chord_only:
            self.setFixedHeight(25)
        chord_y = (self.height() - 23) // 2 if self.line.is_chord_only else 0
        self.set_hovered(self._hovered)
        existing = {id(button.chord): button for button in self.buttons}
        self.buttons = []
        metrics = self.editor.fontMetrics()
        last_right = 0
        for chord in sorted(self.line.chords, key=lambda item: item.offset):
            button = existing.pop(id(chord), None)
            if button is None:
                button = ChordButton(chord, self)
                button.setObjectName("chord")
                button.setToolTip("Click to edit · + or Shift+Enter while editing: add another chord here")
                button.hovered.connect(lambda active, item=chord: self.hover_chord(item, active))
                button.clicked.connect(lambda checked=False, item=chord: self.edit_chord(item))
                button.drag_started.connect(lambda point, item=chord: self.chord_drag_started.emit(item, point))
                button.drag_moved.connect(self.chord_drag_moved.emit)
                button.drag_finished.connect(self.chord_drag_finished.emit)
                button.drag_cancelled.connect(self.chord_drag_cancelled.emit)
            button.setText(chord.symbol)
            button.ensurePolished()
            width = max(25, button.sizeHint().width())
            button.resize(width, 23)
            # The padded hit target can extend left of the first lyric anchor.
            # Keep its full border inside the lane instead of clipping it.
            x = max(0, round(self.editor.anchor_x(chord.offset) - button.text_x()))
            # Keep crowded chords beside each other. Their model offsets stay
            # unchanged; hover and drag feedback show the saved lyric anchor.
            if self.buttons:
                x = max(x, last_right)
            button.setGeometry(x, chord_y, width, 23)
            button.show()
            self.buttons.append(button)
            last_right = max(last_right, x + width + 4)
        if not self.line.is_chord_only:
            self.setFixedHeight(29)
        self._markers = []
        existing_markers = {(button.chord.offset, button.chord.symbol): button
                            for button in self.marker_buttons}
        self.marker_buttons = []
        if self.line.is_chord_only:
            by_chord = {id(button.chord): button for button in self.buttons}
            last_right = 5
            for token in self.line.chord_only_items():
                if isinstance(token, Chord):
                    button = by_chord[id(token)]
                    button.move(last_right, chord_y)
                    last_right += button.width() + 8
                else:
                    button = existing_markers.pop((token.offset, token.symbol), None)
                    if button is None:
                        button = ChordButton(token, self, draggable=False)
                        button.setObjectName("chord")
                        button.setAccessibleName("Bar marker " + token.symbol)
                        button.setToolTip("Click to edit bar marker · Clear and press Enter to remove")
                        button.clicked.connect(lambda checked=False, item=token: self.edit_chord(item))
                    button.setGeometry(last_right, chord_y, max(25, button.sizeHint().width()), 23)
                    button.show()
                    self.marker_buttons.append(button)
                    self._markers.append((last_right, token.symbol))
                    last_right += button.width() + 8
        self._sequence_end = last_right
        self.append_button.move(last_right + 2, chord_y)
        self.lyrics_button.move(last_right + 30, chord_y)
        self.sync_sequence_controls()
        for button in [*existing.values(), *existing_markers.values()]:
            button.hide()
            button.deleteLater()
        self.setMinimumWidth(max(320, last_right + (104 if self.line.is_chord_only else 0), metrics.horizontalAdvance(self.line.text) + 30))
        if self.inline_editor:
            self.position_inline_editor()
            self.inline_editor.raise_()
            self.another_button.raise_()

    def hover_chord(self, chord, active):
        if self._editing or self._drop_anchor is not None or any(button.dragging for button in self.buttons):
            return
        if active:
            self._hover_chord = chord
            self.editor.set_anchor_preview(None if self.line.is_chord_only else chord.offset)
        elif self._hover_chord is chord:
            self._hover_chord = None
            self.editor.set_anchor_preview(None)
        self.update()

    def preview_pointer(self, x):
        if self._editing or self._drop_anchor is not None:
            return
        anchor = self._hover_chord.offset if self._hover_chord is not None else self.anchor_at(x)
        self.editor.set_anchor_preview(None if self.line.is_chord_only else anchor)
        self.update()

    def edit_chord(self, chord: Chord | BarMarker | None, offset: int = 0, *,
                   append: bool = False, insert_after: Chord | None = None):
        if self._editing:
            self.finish_edit(True)
        self._editing = True
        self._edited_chord = chord
        self._insert_after_chord = insert_after
        self._edited_offset = chord.offset if chord else offset
        self._append_entry = append
        self.sync_sequence_controls()
        self.editor.set_anchor_preview(None if self.line.is_chord_only else self._edited_offset)
        self.animation.stop()
        field = InlineChordEdit(chord.symbol if chord else "", self)
        field.setObjectName("inlineChordEditor")
        field.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        field.setValidator(QRegularExpressionValidator(QRegularExpression(r"[^\[\]{}\r\n]*"), field))
        marker_entry = not self.line.text.strip(" \t|:")
        field.setPlaceholderText("Chord or |" if marker_entry else "Chord")
        field.setAccessibleName("Chord symbol or bar marker" if marker_entry else "Chord symbol")
        field.accepted.connect(lambda: self.finish_edit(True))
        field.another_requested.connect(self.add_another_chord)
        field.cancelled.connect(lambda: self.finish_edit(False))
        field.undo_requested.connect(lambda: self.request_history(False))
        field.redo_requested.connect(lambda: self.request_history(True))
        field.navigation_requested.connect(self.navigate_entry)
        field.setToolTip("Shift+Enter: another chord here · Tab: next word · Shift+Tab: previous word · Left/Right: previous/next character")
        self.inline_editor = field
        self.another_button.setFocusProxy(field)
        field.ensurePolished()
        field.textChanged.connect(self.position_inline_editor)
        self.position_inline_editor()
        field.show()
        field.raise_()
        self.another_button.setVisible(not self.line.is_chord_only)
        self.another_button.raise_()
        field.setFocus(Qt.FocusReason.MouseFocusReason)
        field.selectAll()
        self.update()

    def add_another_chord(self) -> None:
        if not self._editing:
            return
        offset = self._edited_offset
        previous = self._insert_after_chord
        chord = self.finish_edit(True)
        self.edit_chord(None, offset, insert_after=chord or previous)

    def navigate_entry(self, direction: int, by_word: bool):
        text = self.line.text
        offset = self._edited_offset
        if by_word:
            boundaries = [i for i, char in enumerate(text)
                          if not char.isspace() and (i == 0 or text[i - 1].isspace())]
            boundaries = sorted(set([0, *boundaries, len(text)]))
        else:
            # Move over visible characters together (e.g. a combining accent),
            # converting Qt's UTF-16 positions to the model's Python offsets.
            finder = QTextBoundaryFinder(QTextBoundaryFinder.BoundaryType.Grapheme, text)
            encoded = text.encode("utf-16-le")
            boundaries = [0]
            while (end := finder.toNextBoundary()) != -1:
                boundaries.append(len(encoded[:end * 2].decode("utf-16-le")))
        candidates = [position for position in boundaries if (position - offset) * direction > 0]
        if not candidates:
            return
        target = min(candidates) if direction > 0 else max(candidates)
        self.finish_edit(True)
        # Open a new draft, preserving any chords already at this boundary.
        self.edit_chord(None, target)

    def position_inline_editor(self):
        field = self.inline_editor
        if field is None:
            return
        reserve = 26 if not self.line.is_chord_only else 0
        width = min(self.width() - reserve, 240, max(32, field.fontMetrics().horizontalAdvance(
            field.text() or field.placeholderText()) + 18))
        x = self.editor.anchor_x(self._edited_offset)
        y = (self.height() - 24) // 2 if self.line.is_chord_only else 0
        button = next((item for item in [*self.buttons, *self.marker_buttons]
                       if item.chord is self._edited_chord), None)
        if button is not None:
            x = button.x()
            y = button.y()
        elif self.line.is_chord_only:
            x = self._sequence_end
        else:
            # A new entry follows the selected chord, or the existing cluster.
            preceding = [item for item in self.buttons if item.chord.offset == self._edited_offset]
            if self._insert_after_chord is not None:
                preceding = [item for item in preceding if item.chord is self._insert_after_chord]
            if preceding:
                x = preceding[-1].geometry().right() + 5
                y = preceding[-1].y()
        x = max(0, min(x, self.width() - width - reserve))
        field.setGeometry(x, y, width, 24)
        self.another_button.move(x + width + 4, y)

    def request_history(self, redo):
        # Close the draft before restoring the song, so focus-out cannot commit
        # an old field into the document being replaced by undo/redo.
        self.finish_edit(False)
        (self.redo_requested if redo else self.undo_requested).emit()

    def finish_edit(self, commit: bool) -> Chord | None:
        if not self._editing:
            return
        field, chord = self.inline_editor, self._edited_chord
        value = field.text().strip()
        had_focus = field.hasFocus()
        self._editing = False
        self.inline_editor = None
        self.another_button.setFocusProxy(None)
        self.another_button.hide()
        self.editor.set_anchor_preview(None)
        field.hide()
        field.deleteLater()
        if had_focus:
            self.setFocus(Qt.FocusReason.OtherFocusReason)
        changed = False
        if not commit:
            self.refresh()
            return
        if isinstance(chord, BarMarker):
            if value != chord.symbol:
                self.replace_bar_marker(chord, value)
                changed = True
        elif value and not value.strip("|:") and not self.line.text.strip(" \t|:"):
            self.insert_bar_marker(value, chord)
            changed = True
        elif chord:
            if value and value != chord.symbol:
                chord.symbol = value
                changed = True
            elif not value:
                self.line.chords[:] = [item for item in self.line.chords if item is not chord]
                changed = True
        elif value:
            chord = Chord(self._edited_offset, value)
            index = next((i + 1 for i, item in enumerate(self.line.chords)
                          if item is self._insert_after_chord), len(self.line.chords))
            self.line.chords.insert(index, chord)
            changed = True
        self.refresh()
        if changed:
            self.changed.emit()
        return chord if isinstance(chord, Chord) and value else None

    def replace_bar_marker(self, marker: BarMarker, value: str):
        start, end = marker.offset, marker.offset + len(marker.symbol)
        text = value if not value.strip("|:") else ""
        # Chords at the marker's start precede it; chords at its end follow it.
        following = next((index for index, chord in enumerate(self.line.chords)
                          if chord.offset == end), len(self.line.chords))
        for chord in self.line.chords:
            if chord.offset >= end:
                chord.offset += len(text) - len(marker.symbol)
        if value and not text:
            self.line.chords.insert(following, Chord(start, value))
        self.line.text = self.line.text[:start] + text + self.line.text[end:]
        self.editor.setText(self.line.text)

    def insert_bar_marker(self, marker: str, replaced: Chord | None):
        """Store bar markers as text, keeping same-boundary chords in order."""
        offset = self._edited_offset
        before_marker = self._append_entry or replaced is not None
        # A replacement splits the chords at this boundary at its own position.
        for chord in self.line.chords:
            if chord is replaced:
                before_marker = False
            elif chord.offset > offset or (chord.offset == offset and not before_marker):
                chord.offset += len(marker)
        if replaced is not None:
            self.line.chords[:] = [chord for chord in self.line.chords if chord is not replaced]
        self.line.text = self.line.text[:offset] + marker + self.line.text[offset:]
        self.editor.setText(self.line.text)

    def show_drop_anchor(self, offset):
        self._hover_chord = None
        self._drop_anchor = offset
        if offset is None:
            self.set_hovered(False)
        else:
            self.animation.stop()
            self._hovered = True
            self.set_reveal(0.0 if self.line.chords else 1.0)
        self.editor.set_anchor_preview(None if self.line.is_chord_only else offset)

    def anchor_at(self, x):
        if self.line.is_chord_only:
            if x >= self._sequence_end:
                return len(self.line.text)
            return min([*self.buttons, *self.marker_buttons],
                       key=lambda button: abs(button.x() - x)).chord.offset
        anchors = [start for start, _ in self.editor.visible_spans()] + [len(self.line.text)]
        return min(anchors, key=lambda index: abs(self.editor.anchor_x(index) - x))

    def mouseMoveEvent(self, event):
        self.preview_pointer(event.position().x())
        super().mouseMoveEvent(event)

    def enterEvent(self, event):
        self.preview_pointer(event.position().x())
        super().enterEvent(event)

    def leaveEvent(self, event):
        if not self._editing:
            self.editor.set_anchor_preview(None)
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            x = event.position().x()
            self.edit_chord(None, self.anchor_at(x),
                            append=self.line.is_chord_only and x >= self._sequence_end)


class LyricLineWidget(QWidget):
    changed = Signal()
    undo_requested = Signal()
    redo_requested = Signal()

    def __init__(self, line: LyricLine):
        super().__init__()
        self.line = line
        self.editor = AnchoredTextEdit(line.text)
        self.editor.setPlaceholderText("Type lyrics here…")
        self.editor.setObjectName("lyricText")
        self.editor.setFixedHeight(25)
        self.lane = ChordLane(line, self.editor)
        self.anchor_timer = QTimer(self)
        self.anchor_timer.setSingleShot(True)
        self.anchor_timer.timeout.connect(self.lane.refresh)
        self.editor.cursorPositionChanged.connect(lambda: self.anchor_timer.start(0))
        self.editor.geometry_changed.connect(lambda: self.anchor_timer.start(0))
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.lane)
        layout.addWidget(self.editor)
        self.editor.textEdited.connect(self.text_changed)
        self.lane.changed.connect(self.chords_changed)
        self.lane.lyrics_requested.connect(self.show_lyrics)
        self.editor.editingFinished.connect(self.sync_editor_visibility)
        self.sync_editor_visibility()
        self.editor.undo_requested.connect(self.undo_requested.emit)
        self.editor.redo_requested.connect(self.redo_requested.emit)
        self.lane.undo_requested.connect(self.undo_requested.emit)
        self.lane.redo_requested.connect(self.redo_requested.emit)

    def sync_editor_visibility(self):
        self.editor.setVisible(not self.line.is_chord_only or self.editor.hasFocus())
        self.layout().activate()
        parent = self.parentWidget()
        if parent is not None and parent.layout() is not None:
            parent.layout().activate()

    def show_lyrics(self):
        self.editor.show()
        self.editor.setFocus(Qt.FocusReason.MouseFocusReason)
        self.editor.selectAll()

    def chords_changed(self):
        self.sync_editor_visibility()
        self.changed.emit()

    def text_changed(self, text: str):
        self.line.replace_text(text)
        self.lane.refresh()
        self.changed.emit()

    def showEvent(self, event):
        super().showEvent(event)
        self.lane.refresh()

    def enterEvent(self, event):
        self.lane.set_hovered(True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.lane.set_hovered(False)
        super().leaveEvent(event)
