"""Drag handles and an internal-only song-sheet move payload."""

import json

from PySide6.QtCore import QMimeData, QPoint, Qt, Signal
from PySide6.QtGui import QDrag
from PySide6.QtWidgets import QApplication, QToolButton

from chord_editor.ui.icons import toolbar_icon

MIME = "application/x-chord-editor-move"


class DragHandle(QToolButton):
    drag_requested = Signal()

    def __init__(self, tooltip):
        super().__init__()
        self.setObjectName("dragHandle")
        self.setIcon(toolbar_icon("grip"))
        self.setFixedSize(20, 25)
        self.setAccessibleName(tooltip)
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.origin = QPoint()

    def mousePressEvent(self, event):
        self.origin = event.position().toPoint()
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if event.buttons() & Qt.MouseButton.LeftButton:
            if (event.position().toPoint() - self.origin).manhattanLength() >= QApplication.startDragDistance():
                self.drag_requested.emit()
                return
        super().mouseMoveEvent(event)


def start_move(source, token: str, kind: str, indices: list[int]):
    mime = QMimeData()
    mime.setData(MIME, json.dumps({"sheet": token, "kind": kind, "indices": indices}).encode())
    drag = QDrag(source)
    drag.setMimeData(mime)
    drag.exec(Qt.DropAction.MoveAction)


def read_move(mime, token):
    if not mime.hasFormat(MIME):
        return None
    try:
        payload = json.loads(bytes(mime.data(MIME)))
        if (payload.get("sheet") != token or payload.get("kind") not in ("lines", "section")
                or not isinstance(payload.get("indices"), list)
                or not payload["indices"] or not all(type(index) is int for index in payload["indices"])):
            return None
        return payload
    except (ValueError, TypeError, AttributeError):
        return None
