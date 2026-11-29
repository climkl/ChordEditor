"""Hover insertion and right-click removal around an editable lyric row."""

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QMenu, QToolButton

from chord_editor.ui.icons import toolbar_icon
from chord_editor.ui.lyric_line import LyricLineWidget
from chord_editor.ui.sheet_drag import DragHandle


class InsertionGutter(QFrame):
    hovered = Signal(bool)
    pointer_moved = Signal(int)

    def __init__(self, parent):
        super().__init__(parent)
        self.setMouseTracking(True)

    def enterEvent(self, event):
        self.pointer_moved.emit(round(event.position().y()))
        self.hovered.emit(True)
        super().enterEvent(event)

    def mouseMoveEvent(self, event):
        self.pointer_moved.emit(round(event.position().y()))
        super().mouseMoveEvent(event)

    def leaveEvent(self, event):
        self.hovered.emit(False)
        super().leaveEvent(event)


class LyricRow(QFrame):
    add_requested = Signal()
    add_above_requested = Signal()
    remove_requested = Signal()
    select_requested = Signal()

    def __init__(self, line=None, *, first=False):
        super().__init__()
        self.first = first
        self.insert_above = False
        self.setObjectName("lyricRow")
        self.setProperty("selected", False)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 14 if first else 0, 0, 10 if line is not None else 0)
        layout.setSpacing(4)
        self.gutter = InsertionGutter(self)
        self.gutter.hovered.connect(self.show_insert_controls)
        self.gutter.pointer_moved.connect(self.position_insert_control)
        self.add_button = QToolButton(self.gutter)
        self.add_button.setObjectName("insertLine")
        self.add_button.setIcon(toolbar_icon("plus"))
        self.add_button.setIconSize(QSize(15, 15))
        self.add_button.setFixedSize(18, 18)
        self.add_button.setAccessibleName("Add lyric line below" if line is not None else "Add the first lyric line")
        policy = self.add_button.sizePolicy()
        policy.setRetainSizeWhenHidden(True)
        self.add_button.setSizePolicy(policy)
        self.add_button.clicked.connect(self.insert_line)
        # Keep a stable gutter while placing insertion in the gap below the row.
        layout.addSpacing(22)
        self.add_button.hide()
        self.lyric = LyricLineWidget(line) if line is not None else None
        self.handle = None
        if self.lyric:
            self.handle = DragHandle("Drag to move this line or all selected lines")
            layout.addWidget(self.handle, alignment=Qt.AlignmentFlag.AlignBottom)
            layout.addWidget(self.lyric, 1)
            for widget in (self, self.handle, self.lyric.editor, self.lyric.lane):
                widget.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
                widget.customContextMenuRequested.connect(lambda pos, target=widget: self.show_remove_menu(target, pos))
        else:
            placeholder = QLabel("Add the first lyric line")
            placeholder.setObjectName("sheetHint")
            layout.addWidget(placeholder, 1)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.gutter.setGeometry(0, 0, 22, self.height())
        self.gutter.raise_()
        self.position_insert_control(0 if self.insert_above else self.height())
        self.add_button.raise_()

    def position_insert_control(self, pointer_y):
        self.insert_above = self.first and pointer_y < self.height() / 2
        if self.lyric:
            y = 0 if self.insert_above else self.height() - self.add_button.height()
            tooltip = "Add lyric line above" if self.insert_above else "Add lyric line below"
        else:
            y = (self.height() - self.add_button.height()) // 2
            tooltip = "Add the first lyric line"
        self.add_button.move(2, max(0, y))
        self.add_button.setAccessibleName(tooltip)

    def insert_line(self):
        if self.insert_above:
            self.add_above_requested.emit()
        else:
            self.add_requested.emit()

    def show_remove_menu(self, widget, position):
        self.select_requested.emit()
        menu = QMenu(self)
        menu.addAction("Remove line", self.remove_requested.emit)
        menu.aboutToHide.connect(menu.deleteLater)
        self.remove_menu = menu
        menu.popup(widget.mapToGlobal(position))

    def show_insert_controls(self, hovered):
        self.add_button.setVisible(hovered)
