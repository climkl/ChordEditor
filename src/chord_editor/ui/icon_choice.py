"""Small exclusive icon toggles with accessible names."""

from PySide6.QtCore import QSize, Signal
from PySide6.QtWidgets import QButtonGroup, QHBoxLayout, QToolButton, QWidget

from chord_editor.ui.icons import toolbar_icon


class IconChoice(QWidget):
    changed = Signal()

    def __init__(self, choices, initial):
        super().__init__()
        self.choices = choices
        self.buttons = {}
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        for index, (value, icon, tooltip) in enumerate(choices):
            button = QToolButton()
            button.setObjectName("optionToggle")
            button.setIcon(toolbar_icon(icon))
            button.setIconSize(QSize(26, 26))
            button.setFixedSize(44, 40)
            button.setCheckable(True)
            button.setAccessibleName(tooltip)
            self.group.addButton(button, index)
            self.buttons[value] = button
            layout.addWidget(button)
        layout.addStretch()
        self.buttons[initial].setChecked(True)
        self.group.buttonClicked.connect(lambda button: self.changed.emit())

    def value(self):
        return self.choices[self.group.checkedId()][0]

    def set_value(self, value):
        if value != self.value():
            self.buttons[value].setChecked(True)
            self.changed.emit()
