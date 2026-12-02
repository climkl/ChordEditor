"""Section insertion controls and hold-to-drag section dividers."""

from PySide6.QtCore import QPoint, QSize, QTimer, Qt, Signal
from PySide6.QtGui import QPainter, QPen
from PySide6.QtWidgets import QToolButton, QWidget

from chord_editor.ui.icons import toolbar_icon
from chord_editor.ui.theme import theme_color


class SectionDivider(QWidget):
    insert_requested = Signal()
    insert_width = 26
    drag_started = Signal(QPoint)
    drag_moved = Signal(QPoint)
    drag_finished = Signal(QPoint)
    drag_cancelled = Signal()

    def __init__(self, name=None):
        super().__init__()
        self.setObjectName("sectionDivider")
        self.setFixedHeight(22)
        self.setCursor(Qt.CursorShape.OpenHandCursor if name else Qt.CursorShape.ArrowCursor)
        self.setAccessibleName(f"Drag entire {name} section" if name else "Section boundary")
        self.insert_button = QToolButton(self)
        self.insert_button.setObjectName("insertSection")
        self.insert_button.setIcon(toolbar_icon("section"))
        self.insert_button.setIconSize(QSize(17, 17))
        self.insert_button.setToolTip("Add section")
        self.insert_button.setToolButtonStyle(Qt.ToolButtonStyle.ToolButtonIconOnly)
        self.insert_button.setAccessibleName("Add section here")
        self.insert_button.setFixedSize(self.insert_width, 22)
        self.insert_button.clicked.connect(self.insert_requested.emit)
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
        active = bool(self.name) and (self.hovered or self.dragging)
        if active:
            painter.fillRect(self.rect(), theme_color("#e6f1eb"))
        painter.setPen(QPen(theme_color("#8aaf9a" if active else "#dce4df"), 1))
        painter.drawLine(self.insert_width + 8, self.height() // 2, self.width(), self.height() // 2)
        if active:
            for x in (-6, 0, 6):
                painter.setPen(QPen(theme_color("#548369"), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                painter.drawPoint(self.width() // 2 + x, self.height() // 2 - 3)
                painter.drawPoint(self.width() // 2 + x, self.height() // 2 + 3)
        if self.dragging:
            font = painter.font()
            font.setPixelSize(11)
            painter.setFont(font)
            text = f"Moving {self.name} — release to place · Esc to cancel"
            area = self.rect().adjusted(self.insert_width + 18, 0, -10, 0)
            text = painter.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, area.width())
            background = area.adjusted(0, 2, 0, -2)
            background.setWidth(painter.fontMetrics().horizontalAdvance(text) + 8)
            painter.fillRect(background, theme_color("#e6f1eb"))
            painter.setPen(theme_color("#356b55"))
            painter.drawText(area, Qt.AlignmentFlag.AlignVCenter, text)

    def mousePressEvent(self, event):
        if self.name and event.button() == Qt.MouseButton.LeftButton:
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

    def cancel_drag(self):
        self.hold_timer.stop()
        self.pressed = False
        self.dragging = False
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.update()
        self.drag_cancelled.emit()

    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape and self.pressed:
            self.cancel_drag()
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
