"""Hold a section's divider briefly to drag the entire section."""

from PySide6.QtCore import QPoint, QTimer, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QWidget


class SectionDivider(QWidget):
    drag_started = Signal(QPoint)
    drag_moved = Signal(QPoint)
    drag_finished = Signal(QPoint)
    drag_cancelled = Signal()

    def __init__(self, name):
        super().__init__()
        self.setObjectName("sectionDivider")
        self.setFixedHeight(22)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.setAccessibleName(f"Drag entire {name} section")
        self.origin = QPoint()
        self.last_position = QPoint()
        self.pressed = False
        self.name = name
        self.dragging = False
        self.hovered = False
        self.hold_timer = QTimer(self)
        self.hold_timer.setSingleShot(True)
        self.hold_timer.setInterval(300)
        self.hold_timer.timeout.connect(self.begin_drag)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)

    def paintEvent(self, event):
        painter = QPainter(self)
        active = self.hovered or self.dragging
        if active:
            painter.fillRect(self.rect(), QColor("#e6f1eb"))
        painter.setPen(QPen(QColor("#8aaf9a" if active else "#dce4df"), 1))
        painter.drawLine(0, self.height() // 2, self.width(), self.height() // 2)
        if active:
            for x in (-6, 0, 6):
                painter.setPen(QPen(QColor("#548369"), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                painter.drawPoint(self.width() // 2 + x, self.height() // 2 - 3)
                painter.drawPoint(self.width() // 2 + x, self.height() // 2 + 3)
        if self.dragging:
            font = painter.font()
            font.setPixelSize(11)
            painter.setFont(font)
            painter.drawText(self.rect().adjusted(10, 0, -10, 0), Qt.AlignmentFlag.AlignVCenter,
                             f"Moving {self.name} — release to place · Esc to cancel")

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self.origin = event.position().toPoint()
            self.last_position = event.globalPosition().toPoint()
            self.pressed = True
            self.setFocus(Qt.FocusReason.MouseFocusReason)
            self.hold_timer.start()
            event.accept()

    def mouseMoveEvent(self, event):
        if self.pressed:
            self.last_position = event.globalPosition().toPoint()
            if self.dragging:
                self.drag_moved.emit(self.last_position)
            event.accept()

    def mouseReleaseEvent(self, event):
        self.hold_timer.stop()
        self.pressed = False
        moving = self.dragging
        self.dragging = False
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.update()
        if moving:
            self.drag_finished.emit(event.globalPosition().toPoint())
        event.accept()

    def begin_drag(self):
        if not self.pressed:
            return
        self.dragging = True
        self.setCursor(Qt.CursorShape.ClosedHandCursor)
        self.update()
        self.drag_started.emit(self.last_position)

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self.pressed:
            self.hold_timer.stop()
            self.pressed = False
            self.dragging = False
            self.setCursor(Qt.CursorShape.OpenHandCursor)
            self.update()
            self.drag_cancelled.emit()
            event.accept()
        else:
            super().keyPressEvent(event)

    def enterEvent(self, event):
        self.hovered = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event):
        self.hovered = False
        self.update()
        super().leaveEvent(event)
