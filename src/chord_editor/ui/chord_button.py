"""Click to edit a chord; hold to move its anchor."""

from PySide6.QtCore import QPoint, QTimer, Qt, Signal
from PySide6.QtWidgets import QPushButton


class ChordButton(QPushButton):
    hovered = Signal(bool)
    drag_started = Signal(QPoint)
    drag_moved = Signal(QPoint)
    drag_finished = Signal(QPoint)
    drag_cancelled = Signal()

    def __init__(self, chord, parent):
        super().__init__(chord.symbol, parent)
        self.setMouseTracking(True)
        self.chord = chord
        self.held = False
        self.dragging = False
        self.pointer = QPoint()
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.setInterval(300)
        self.timer.timeout.connect(self.begin_drag)

    def enterEvent(self, event):
        self.hovered.emit(True)
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.hovered.emit(False)
        super().leaveEvent(event)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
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
