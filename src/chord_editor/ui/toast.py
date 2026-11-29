"""Reusable, non-modal feedback that disappears automatically."""

from PySide6.QtCore import QEvent, QTimer, Qt
from PySide6.QtWidgets import QLabel


class Toast(QLabel):
    def __init__(self, host):
        super().__init__(host)
        self.host = host
        self.setObjectName("toast")
        self.setWordWrap(True)
        self.setTextFormat(Qt.TextFormat.PlainText)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.setAccessibleName("Feedback")
        self.timer = QTimer(self)
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.hide)
        host.installEventFilter(self)
        self.hide()

    def show_message(self, message, duration=2600):
        self.setText(message)
        self.setFixedWidth(min(max(220, self.fontMetrics().horizontalAdvance(message) + 40), max(80, self.host.width() - 40)))
        self.adjustSize()
        self.reposition()
        self.show()
        self.raise_()
        self.timer.start(duration)

    def reposition(self):
        self.move(max(0, (self.host.width() - self.width()) // 2), max(0, self.host.height() - self.height() - 20))

    def eventFilter(self, watched, event):
        host = getattr(self, "host", None)
        if host is not None and watched is host and event.type() == QEvent.Type.Resize:
            self.reposition()
        return super().eventFilter(watched, event)
