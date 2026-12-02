"""Hover insertion and removal around an editable lyric row."""

from PySide6.QtCore import QPoint, QSize, Qt, Signal
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QToolButton

from chord_editor.ui.icons import toolbar_icon
from chord_editor.ui.hover_actions import HoverFrame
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


class LyricRow(HoverFrame):
    add_requested = Signal()
    add_above_requested = Signal()
    remove_requested = Signal()

    def __init__(self, line=None, *, first=False):
        super().__init__("Remove line" if line is not None else None)
        self.first = first
        self.insert_above = False
        self.setObjectName("lyricRow")
        self.setProperty("selected", False)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 0, 8, 12 if line is not None else 0)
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
        self.add_button.setToolTip(self.add_button.accessibleName())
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
            self.remove_button.clicked.connect(self.remove_requested.emit)
            layout.addWidget(self.remove_button, alignment=Qt.AlignmentFlag.AlignBottom)
            for widget in (self, self.handle, self.lyric.editor, self.lyric.lane):
                widget.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        else:
            placeholder = QLabel("Add the first lyric line")
            placeholder.setObjectName("sheetHint")
            layout.addWidget(placeholder, 1)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.update_insert_gutter()

    def moveEvent(self, event):
        super().moveEvent(event)
        self.update_insert_gutter()

    def showEvent(self, event):
        super().showEvent(event)
        self.update_insert_gutter()

    def visible_line(self):
        if self.lyric:
            return self.lyric.lane if self.lyric.editor.isHidden() else self.lyric.editor
        return self

    def next_row(self):
        parent_layout = self.parentWidget().layout() if self.parentWidget() else None
        if parent_layout:
            index = parent_layout.indexOf(self) + 1
            item = parent_layout.itemAt(index)
            if item and isinstance(item.widget(), LyricRow):
                return item.widget()
        return None

    def update_insert_gutter(self):
        parent = self.parentWidget() or self
        # The gap extends into the following row's empty chord lane. Parent
        # the gutter to the section so the button is not clipped at our edge.
        if self.gutter.parentWidget() is not parent:
            self.gutter.setParent(parent)
            self.gutter.show()
        origin = self.mapTo(parent, QPoint())
        visible = self.visible_line()
        top = origin.y() if self.first else visible.mapTo(parent, QPoint()).y()
        following = self.next_row()
        bottom = (following.visible_line().mapTo(parent, QPoint()).y()
                  if following else origin.y() + self.height())
        self.gutter.setGeometry(origin.x(), top, 22, max(self.add_button.height(), bottom - top))
        self.gutter.raise_()
        self.place_insert_control()
        self.add_button.raise_()

    def position_insert_control(self, pointer_y):
        row_y = self.gutter.mapToGlobal(QPoint(0, pointer_y)).y() - self.mapToGlobal(QPoint()).y()
        self.insert_above = self.first and row_y < self.height() / 2
        self.update_insert_gutter()

    def place_insert_control(self):
        if self.lyric:
            visible = self.visible_line()
            gap_top = visible.mapToGlobal(visible.rect().bottomLeft()).y()
            following = self.next_row()
            gap_bottom = (following.visible_line().mapToGlobal(QPoint()).y()
                          if following else self.mapToGlobal(QPoint(0, self.height())).y())
            center = (gap_top + gap_bottom) // 2 - self.gutter.mapToGlobal(QPoint()).y()
            y = 0 if self.insert_above else center - self.add_button.rect().center().y()
            tooltip = "Add lyric line above" if self.insert_above else "Add lyric line below"
        else:
            y = (self.height() - self.add_button.height()) // 2
            tooltip = "Add the first lyric line"
        self.add_button.move(2, max(0, min(y, self.gutter.height() - self.add_button.height())))
        self.add_button.setAccessibleName(tooltip)
        self.add_button.setToolTip(tooltip)

    def insert_line(self):
        if self.insert_above:
            self.add_above_requested.emit()
        else:
            self.add_requested.emit()

    def show_insert_controls(self, hovered):
        self.add_button.setVisible(hovered)
