"""Prevent a navigation click's second click from reaching the new page."""

from PySide6.QtCore import QEvent, QObject, QTimer
from PySide6.QtWidgets import QApplication, QWidget


class NavigationClickGuard(QObject):
    def __init__(self, pages):
        super().__init__(pages)
        self.pages = pages
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        pages.destroyed.connect(self.timer.stop)
        QApplication.instance().installEventFilter(self)

    def start(self):
        self.timer.start(QApplication.doubleClickInterval())

    def eventFilter(self, watched, event):
        if (self.timer.isActive()
                and event.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease,
                                     QEvent.Type.MouseButtonDblClick)
                and isinstance(watched, QWidget)
                and (watched is self.pages or self.pages.isAncestorOf(watched))):
            event.accept()
            return True
        return False
