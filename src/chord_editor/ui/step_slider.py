"""Minus / slider / plus control with one commit per drag gesture."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import QHBoxLayout, QLabel, QSlider, QToolButton, QWidget


class StepSlider(QWidget):
    valueChanged = Signal(int)
    committed = Signal(int)

    def __init__(self, minimum, maximum, value, *, step=1, suffix="", signed=False, label="Value"):
        super().__init__()
        self.suffix, self.signed, self.label = suffix, signed, label
        self._setting = False
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self.minus_button = QToolButton()
        self.minus_button.setObjectName("sliderStep")
        self.minus_button.setText("−")
        self.minus_button.setFixedSize(22, 28)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setObjectName("stepSlider")
        self.slider.setRange(minimum, maximum)
        self.slider.setSingleStep(step)
        self.slider.setMinimumWidth(65)
        self.slider.setFixedHeight(28)
        self.slider.setAccessibleName(label)
        self.plus_button = QToolButton()
        self.plus_button.setObjectName("sliderStep")
        self.plus_button.setText("+")
        self.plus_button.setAccessibleName(f"Increase {label.lower()}")
        self.plus_button.setFixedSize(22, 28)
        self.value_label = QLabel()
        self.value_label.setObjectName("sliderValue")
        self.value_label.setMinimumWidth(34)
        for widget in (self.minus_button, self.slider, self.plus_button, self.value_label):
            layout.addWidget(widget, 1 if widget is self.slider else 0)
        self.minus_button.clicked.connect(lambda: self.slider.setValue(max(minimum, self.value() - step)))
        self.plus_button.clicked.connect(lambda: self.slider.setValue(min(maximum, self.value() + step)))
        self.slider.valueChanged.connect(self.on_value_changed)
        self.slider.sliderReleased.connect(lambda: self.committed.emit(self.value()))
        self.setValue(value)

    def on_value_changed(self, value):
        text = (f"{value:+d}" if self.signed else str(value)) + self.suffix
        self.value_label.setText(text)
        self.valueChanged.emit(value)
        if not self._setting and not self.slider.isSliderDown():
            self.committed.emit(value)

    def value(self):
        return self.slider.value()

    def setValue(self, value):
        self._setting = True
        try:
            self.slider.setValue(value)
            text = (f"{self.value():+d}" if self.signed else str(self.value())) + self.suffix
            self.value_label.setText(text)
        finally:
            self._setting = False
