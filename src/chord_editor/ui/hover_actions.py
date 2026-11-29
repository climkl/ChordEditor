"""Hover removal controls that reserve their space in the layout."""

from PySide6.QtCore import QEvent, QSize, Qt
from PySide6.QtWidgets import QFrame, QToolButton, QWidget

from chord_editor.ui.icons import toolbar_icon


class HoverFrame(QFrame):
    def __init__(self, remove_label=None):
        super().__init__()
        self.setProperty("remove_hover", False)
        self.remove_button = None
        if remove_label:
            self.remove_button = QToolButton(self)
            self.remove_button.setObjectName("removeItem")
            self.remove_button.setIcon(toolbar_icon("minus"))
            self.remove_button.setIconSize(QSize(15, 15))
            self.remove_button.setFixedSize(20, 20)
            self.remove_button.setToolTip(remove_label)
            self.remove_button.setAccessibleName(remove_label)
            self.remove_button.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
            policy = self.remove_button.sizePolicy()
            policy.setRetainSizeWhenHidden(True)
            self.remove_button.setSizePolicy(policy)
            self.remove_button.hide()
            self.remove_button.installEventFilter(self)

    def eventFilter(self, watched, event):
        if watched is self.remove_button:
            if event.type() == QEvent.Type.Enter:
                self.set_remove_hover(True)
            elif event.type() in (QEvent.Type.Leave, QEvent.Type.Hide):
                self.set_remove_hover(False)
        return super().eventFilter(watched, event)

    def set_remove_hover(self, hovered):
        if self.property("remove_hover") != hovered:
            self.setProperty("remove_hover", hovered)
            for widget in (self, *self.findChildren(QWidget)):
                widget.style().unpolish(widget)
                widget.style().polish(widget)
                widget.update()

    def enterEvent(self, event):
        if self.remove_button:
            self.remove_button.show()
        super().enterEvent(event)

    def leaveEvent(self, event):
        if self.remove_button:
            self.remove_button.hide()
        super().leaveEvent(event)
