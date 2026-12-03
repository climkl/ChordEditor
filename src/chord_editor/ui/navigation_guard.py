"""Prevent a navigation click's second click from reaching the new page."""

from PySide6.QtCore import QElapsedTimer, QEvent, QObject
from PySide6.QtWidgets import QApplication, QWidget


class NavigationClickGuard(QObject):
    def __init__(self, pages):
        super().__init__(pages)
        self.pages = pages
        self.elapsed = QElapsedTimer()
        self.interval = 0
        QApplication.instance().installEventFilter(self)

    def start(self):
        self.interval = QApplication.doubleClickInterval()
        self.elapsed.start()

    def eventFilter(self, watched, event):
        # Check elapsed time directly: a busy event loop or a coarse timer can
        # delay timeout delivery and otherwise swallow a later, intentional click.
        if (self.elapsed.isValid() and self.elapsed.elapsed() < self.interval
                and event.type() in (QEvent.Type.MouseButtonPress, QEvent.Type.MouseButtonRelease,
                                     QEvent.Type.MouseButtonDblClick)
                and isinstance(watched, QWidget)
                and (watched is self.pages or self.pages.isAncestorOf(watched))):
            event.accept()
            return True
        return False
