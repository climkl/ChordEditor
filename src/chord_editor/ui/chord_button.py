"""Click to edit a chord; hold to move its anchor."""

from PySide6.QtCore import QPoint, QTimer, Qt, Signal
from PySide6.QtGui import QFontMetricsF, QPainter
from PySide6.QtWidgets import QPushButton, QStyle, QStyleOptionButton

from chord_editor.ui.chord_text import chord_width, draw_chord


class ChordButton(QPushButton):
    hovered = Signal(bool)
    drag_started = Signal(QPoint)
    drag_moved = Signal(QPoint)
    drag_finished = Signal(QPoint)
    drag_cancelled = Signal()

    def __init__(self, chord, parent, *, draggable: bool = True):
        super().__init__(chord.symbol, parent)
        self.setMouseTracking(True)
        self.chord = chord
        self.draggable = draggable
        self.held = False
        self.dragging = False
        self.pointer = QPoint()
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(300)
        self.timer.timeout.connect(self.begin_drag)

    def sizeHint(self):
        size = super().sizeHint()
        size.setWidth(size.width() + round(chord_width(self.text(), self.font())
                                          - self.fontMetrics().horizontalAdvance(self.text())))
        return size

    def paintEvent(self, event):
        option = QStyleOptionButton()
        self.initStyleOption(option)
        option.text = ""
        painter = QPainter(self)
        self.style().drawControl(QStyle.ControlElement.CE_PushButton, option, painter, self)
        area = self.style().subElementRect(QStyle.SubElement.SE_PushButtonContents, option, self)
        painter.setFont(self.font())
        painter.setPen(self.palette().buttonText().color())
        metrics = QFontMetricsF(self.font())
        x = self.text_x()
        baseline = area.y() + (area.height() - metrics.height()) / 2 + metrics.ascent()
        draw_chord(painter, x, baseline, self.text())

    def text_x(self) -> float:
        """Text origin inside the padded hit target, also used for anchoring."""
        option = QStyleOptionButton()
        self.initStyleOption(option)
        area = self.style().subElementRect(QStyle.SubElement.SE_PushButtonContents, option, self)
        return area.x() + (area.width() - chord_width(self.text(), self.font())) / 2

    def enterEvent(self, event):
        self.hovered.emit(True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.hovered.emit(False)
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if self.draggable and event.button() == Qt.MouseButton.LeftButton:
            self.held = True
            self.pointer = event.globalPosition().toPoint()
            self.timer.start()
        super().mousePressEvent(event)

    def begin_drag(self):
        if self.held:
            self.dragging = True
            self.setDown(False)
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
            self.drag_started.emit(self.pointer)

    def mouseMoveEvent(self, event):
        self.pointer = event.globalPosition().toPoint()
        if self.dragging:
            self.drag_moved.emit(self.pointer)
            event.accept()
        else:
            self.hovered.emit(True)
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self.timer.stop()
        self.held = False
        if self.dragging:
            self.dragging = False
            self.setDown(False)
            self.unsetCursor()
            self.drag_finished.emit(event.globalPosition().toPoint())
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self.held:
            self.timer.stop()
            self.held = self.dragging = False
            self.setDown(False)
            self.unsetCursor()
            self.drag_cancelled.emit()
            event.accept()
        else:
            super().keyPressEvent(event)
