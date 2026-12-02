"""Song tabs with equal text and close-button edge padding."""

from PySide6.QtCore import QRect, QSize, Qt
from PySide6.QtGui import QPainter
from PySide6.QtWidgets import QStyle, QStyleOptionTab, QTabBar


class SessionTabs(QTabBar):
    padding = 10
    gap = 10

    def __init__(self, parent=None):
        super().__init__(parent)
        self._home_active = False

    def set_home_active(self, active: bool) -> None:
        self._home_active = active
        self.update()

    def tabSizeHint(self, index):
        width = self.fontMetrics().horizontalAdvance(self.tabText(index))
        return QSize(min(260, max(110, width + 20 + self.gap + 2 * self.padding)), 36)

    def tabLayoutChange(self):
        super().tabLayoutChange()
        for index in range(self.count()):
            button = self.tabButton(index, QTabBar.ButtonPosition.RightSide)
            if button:
                rect = self.tabRect(index)
                button.move(rect.right() + 1 - self.padding - button.width(),
                            rect.top() + (rect.height() - button.height()) // 2)

    def paintEvent(self, event):
        painter = QPainter(self)
        for index in range(self.count()):
            option = QStyleOptionTab()
            self.initStyleOption(option, index)
            if self._home_active:
                option.state &= ~(QStyle.StateFlag.State_Selected | QStyle.StateFlag.State_HasFocus)
            self.style().drawControl(QStyle.ControlElement.CE_TabBarTabShape, option, painter, self)
            rect = self.tabRect(index)
            label = QRect(rect.left() + self.padding, rect.top(),
                          rect.width() - 2 * self.padding - 20 - self.gap, rect.height())
            painter.setPen(option.palette.color(option.palette.ColorRole.WindowText))
            painter.drawText(label, Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                             self.fontMetrics().elidedText(self.tabText(index), self.elideMode(), label.width()))
