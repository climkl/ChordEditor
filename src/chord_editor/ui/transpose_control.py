"""One semitone per click, with the current key displayed separately."""

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QHBoxLayout, QToolButton, QWidget


class TransposeControl(QWidget):
    requested = Signal(int)
    unavailable = Signal()

    def __init__(self):
        super().__init__()
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self.minus_button = QToolButton()
        self.plus_button = QToolButton()
        for button, text, amount, tooltip in (
            (self.minus_button, "−", -1, "Transpose down one semitone"),
            (self.plus_button, "+", 1, "Transpose up one semitone"),
        ):
            button.setObjectName("sliderStep")
            button.setText(text)
            button.setFixedSize(28, 28)
            button.setToolTip(tooltip)
            button.setAccessibleName(tooltip)
            button.clicked.connect(lambda checked=False, delta=amount: self.requested.emit(delta))
            layout.addWidget(button)
        self.blocker = QToolButton(self)
        self.blocker.setObjectName("transposeBlocker")
        self.blocker.setAccessibleName("Set the song key before transposing")
        self.blocker.setToolTip("Set the song key before transposing")
        self.blocker.clicked.connect(lambda: self.unavailable.emit())
        self.blocker.hide()

    def set_available(self, available):
        self.minus_button.setEnabled(available)
        self.plus_button.setEnabled(available)
        self.blocker.setVisible(not available)
        self.blocker.raise_()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.blocker.setGeometry(self.rect())
