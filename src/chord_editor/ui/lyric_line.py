"""An editable lyric line with a clickable, character-anchored chord lane."""

from PySide6.QtCore import QTextBoundaryFinder, QEasingCurve, QPoint, Property, QPropertyAnimation, QRectF, QRegularExpression, Qt, Signal
from PySide6.QtGui import QColor, QKeySequence, QPainter, QPen, QRegularExpressionValidator, QTextLayout
from PySide6.QtWidgets import QLineEdit, QVBoxLayout, QWidget

from chord_editor.domain.document import Chord, LyricLine
from chord_editor.ui.chord_button import ChordButton


class InlineChordEdit(QLineEdit):
    accepted = Signal()
    cancelled = Signal()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            self.cancelled.emit()
        elif event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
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

    def __init__(self, text=""):
        super().__init__(text)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.anchor_preview: int | None = None
        self.context_target = False

    def set_anchor_preview(self, offset):
        self.anchor_preview = offset
        self.update()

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
        if self.anchor_preview is None and not self.context_target:
            return
        if self.context_target:
            painter = QPainter(self)
            painter.setPen(Qt.PenStyle.NoPen)
            color = QColor("#49ae7b")
            color.setAlpha(40)
            painter.setBrush(color)
            painter.drawRoundedRect(QRectF(self.anchor_x(0) - 2, 2,
                                          self.fontMetrics().horizontalAdvance(self.text()) + 8, self.height() - 4), 3, 3)
            painter.end()
        if self.anchor_preview is None:
            return
        span = self.preview_span(self.anchor_preview)
        if span is None:
            return
        x = self.anchor_x(span[0])
        width = max(1, self.anchor_x(span[1]) - x)
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = QColor("#49ae7b")
        color.setAlpha(65)
        painter.setBrush(color)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(QRectF(x, 3, width, self.height() - 6), 2, 2)
        painter.setPen(QPen(QColor("#238356"), 2))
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
    chord_drag_started = Signal(object, QPoint)
    chord_drag_moved = Signal(QPoint)
    chord_drag_finished = Signal(QPoint)
    chord_drag_cancelled = Signal()

    def __init__(self, line: LyricLine, editor: AnchoredTextEdit):
        super().__init__()
        self.line = line
        self.editor = editor
        self.buttons: list[ChordButton] = []
        self.inline_editor = None
        self._edited_chord = None
        self._edited_offset = 0
        self._hover_chord = None
        self._drop_anchor = None
        self._reveal = 0.0
        self._hovered = False
        self._editing = False
        self.animation = QPropertyAnimation(self, b"reveal", self)
        self.animation.setDuration(150)
        self.animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)
        self.refresh()

    def get_reveal(self):
        return self._reveal

    def set_reveal(self, value):
        self._reveal = value
        self.setFixedHeight(29 if self.line.chords else 5 + round(19 * value))
        self.update()

    reveal = Property(float, get_reveal, set_reveal)

    def set_hovered(self, hovered):
        self._hovered = hovered
        if not hovered and not self._editing:
            self.editor.set_anchor_preview(None)
        self.animation.stop()
        if self._editing:
            self.setFixedHeight(24)
            return
        if self.line.chords:
            self.set_reveal(0.0)
            return
        self.animation.setStartValue(self._reveal)
        self.animation.setEndValue(1.0 if hovered else 0.0)
        self.animation.start()

    def paintEvent(self, event):
        super().paintEvent(event)
        if self._hover_chord is not None and not self._editing and self._drop_anchor is None:
            button = next((item for item in self.buttons if item.chord is self._hover_chord), None)
            if button is not None:
                painter = QPainter(self)
                painter.setRenderHint(QPainter.RenderHint.Antialiasing)
                painter.setPen(QPen(QColor("#438d6a"), 1.5, Qt.PenStyle.DotLine))
                span = self.editor.preview_span(self._hover_chord.offset)
                if span is not None:
                    painter.drawLine(button.geometry().center().x(), button.geometry().bottom() + 1,
                                     self.editor.anchor_x(span[0]), self.height() - 1)
                painter.end()
        if self._editing or self.line.chords or self._reveal <= 0.01:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setOpacity(self._reveal)
        width = min(74, self.width() - 6)
        anchor = self.editor.anchor_preview
        x = self.editor.anchor_x(anchor if anchor is not None else 0)
        x = max(3, min(x, self.width() - width - 3))
        frame = QRectF(x, self.height() - 20, width, 18)
        painter.setPen(QPen(QColor("#98b8ac"), 1, Qt.PenStyle.DashLine))
        painter.setBrush(QColor("#f2f8f5"))
        painter.drawRoundedRect(frame, 4, 4)
        painter.setPen(QColor("#356b55"))
        font = painter.font()
        font.setPixelSize(11)
        painter.setFont(font)
        painter.drawText(frame.adjusted(7, 0, -7, 0), Qt.AlignmentFlag.AlignVCenter,
                         "drop chord" if self._drop_anchor is not None else "add chord")

    def refresh(self):
        self.editor.ensurePolished()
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
                button.hovered.connect(lambda active, item=chord: self.hover_chord(item, active))
                button.clicked.connect(lambda checked=False, item=chord: self.edit_chord(item))
                button.drag_started.connect(lambda point, item=chord: self.chord_drag_started.emit(item, point))
                button.drag_moved.connect(self.chord_drag_moved.emit)
                button.drag_finished.connect(self.chord_drag_finished.emit)
                button.drag_cancelled.connect(self.chord_drag_cancelled.emit)
            button.setText(chord.symbol)
            width = max(25, button.sizeHint().width())
            x = max(self.editor.anchor_x(chord.offset), last_right)
            button.setGeometry(x, 0, width, 23)
            button.show()
            self.buttons.append(button)
            last_right = x + width + 4
        for button in existing.values():
            button.hide()
            button.deleteLater()
        self.setMinimumWidth(max(320, last_right, metrics.horizontalAdvance(self.line.text) + 30))
        if self.inline_editor:
            self.inline_editor.raise_()

    def hover_chord(self, chord, active):
        if self._editing or self._drop_anchor is not None or any(button.dragging for button in self.buttons):
            return
        if active:
            self._hover_chord = chord
            self.editor.set_anchor_preview(chord.offset)
        elif self._hover_chord is chord:
            self._hover_chord = None
            self.editor.set_anchor_preview(None)
        self.update()

    def preview_pointer(self, x):
        if self._editing or self._drop_anchor is not None:
            return
        anchor = self._hover_chord.offset if self._hover_chord is not None else self.anchor_at(x)
        self.editor.set_anchor_preview(anchor)

    def edit_chord(self, chord: Chord | None, offset: int = 0):
        if self._editing:
            self.finish_edit(True)
        self._editing = True
        self._edited_chord = chord
        self._edited_offset = chord.offset if chord else offset
        self.editor.set_anchor_preview(self._edited_offset)
        self.animation.stop()
        self.setFixedHeight(24)
        field = InlineChordEdit(chord.symbol if chord else "", self)
        field.setObjectName("inlineChordEditor")
        field.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        field.setValidator(QRegularExpressionValidator(QRegularExpression(r"[^\[\]{}\r\n]*"), field))
        field.setPlaceholderText("Chord")
        field.setAccessibleName("Chord symbol")
        x = max(0, min(self.editor.anchor_x(self._edited_offset), self.width() - 90))
        field.setGeometry(x, 0, 90, 24)
        field.accepted.connect(lambda: self.finish_edit(True))
        field.cancelled.connect(lambda: self.finish_edit(False))
        self.inline_editor = field
        field.show()
        field.raise_()
        field.setFocus(Qt.FocusReason.MouseFocusReason)
        field.selectAll()
        self.update()

    def finish_edit(self, commit):
        if not self._editing:
            return
        field, chord = self.inline_editor, self._edited_chord
        value = field.text().strip()
        self._editing = False
        self.inline_editor = None
        self.editor.set_anchor_preview(None)
        field.hide()
        field.deleteLater()
        changed = False
        if not commit:
            self.refresh()
            return
        if chord:
            if value and value != chord.symbol:
                chord.symbol = value
                changed = True
            elif not value:
                self.line.chords[:] = [item for item in self.line.chords if item is not chord]
                changed = True
        elif value:
            self.line.chords.append(Chord(self._edited_offset, value))
            changed = True
        self.refresh()
        if changed:
            self.changed.emit()

    def show_drop_anchor(self, offset):
        self._hover_chord = None
        self._drop_anchor = offset
        if offset is None:
            self.set_hovered(False)
        else:
            self.animation.stop()
            self._hovered = True
            self.set_reveal(0.0 if self.line.chords else 1.0)
        self.editor.set_anchor_preview(offset)

    def anchor_at(self, x):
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
            self.edit_chord(None, self.anchor_at(event.position().x()))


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
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self.lane)
        layout.addWidget(self.editor)
        self.editor.textEdited.connect(self.text_changed)
        self.lane.changed.connect(self.changed.emit)
        self.editor.undo_requested.connect(self.undo_requested.emit)
        self.editor.redo_requested.connect(self.redo_requested.emit)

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
