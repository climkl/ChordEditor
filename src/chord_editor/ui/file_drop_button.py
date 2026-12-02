"""Home action button accepting one supported local file."""

from pathlib import Path

from PySide6.QtCore import QMimeData, Qt, Signal
from PySide6.QtGui import QDragEnterEvent, QDragLeaveEvent, QDragMoveEvent, QDropEvent
from PySide6.QtWidgets import QPushButton


class FileDropButton(QPushButton):
    file_dropped = Signal(str)

    def __init__(self, text: str, extensions: tuple[str, ...]):
        super().__init__(text)
        self.extensions = extensions
        self.setAcceptDrops(True)
        self.setToolTip("Click to choose a file, or drag and drop one here.")

    def _file_path(self, mime: QMimeData) -> Path | None:
        urls = mime.urls()
        if len(urls) != 1 or not urls[0].isLocalFile():
            return None
        path = Path(urls[0].toLocalFile())
        return path if path.suffix.lower() in self.extensions and path.is_file() else None

    def _highlight(self, active: bool) -> None:
        self.setProperty("fileDragActive", active)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        self.dragMoveEvent(event)

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        valid = (bool(event.possibleActions() & Qt.DropAction.CopyAction)
                 and self._file_path(event.mimeData()) is not None)
        self._highlight(valid)
        if valid:
            event.setDropAction(Qt.DropAction.CopyAction)
            event.accept()
        else:
            event.ignore()

    def dragLeaveEvent(self, event: QDragLeaveEvent) -> None:
        self._highlight(False)
        event.accept()

    def dropEvent(self, event: QDropEvent) -> None:
        self._highlight(False)
        path = self._file_path(event.mimeData())
        if path is None or not event.possibleActions() & Qt.DropAction.CopyAction:
            event.ignore()
            return
        event.setDropAction(Qt.DropAction.CopyAction)
        event.accept()
        self.file_dropped.emit(str(path))
