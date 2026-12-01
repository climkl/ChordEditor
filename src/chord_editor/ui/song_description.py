"""Optional plain-text description and footer, sharing document history."""

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QKeySequence
from PySide6.QtWidgets import QFrame, QLabel, QTextEdit, QToolButton, QVBoxLayout, QWidget


class DescriptionEdit(QTextEdit):
    undo_requested = Signal()
    redo_requested = Signal()
    editing_finished = Signal()

    def __init__(self, text: str, *, footer: bool = False):
        super().__init__()
        self.setObjectName("songFooter" if footer else "songDescription")
        self.setAccessibleName("Song footer" if footer else "Song description")
        self.setAcceptRichText(False)
        self.setUndoRedoEnabled(False)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.NoContextMenu)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setPlaceholderText("Copyright, licensing, or footer notes…" if footer else "Description or performance notes…")
        self.setPlainText(text)
        self.document().documentLayout().documentSizeChanged.connect(self.fit_height)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.fit_height()

    def fit_height(self, *args):
        height = round(self.document().size().height()) + 12
        self.setFixedHeight(max(64, min(320, height)))

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit_height()

    def focusOutEvent(self, event):
        super().focusOutEvent(event)
        self.editing_finished.emit()

    def keyPressEvent(self, event):
        if event.matches(QKeySequence.StandardKey.Undo):
            self.undo_requested.emit()
        elif (event.matches(QKeySequence.StandardKey.Redo)
              or QKeySequence(event.keyCombination()) == QKeySequence("Ctrl+Shift+Z")):
            self.redo_requested.emit()
        else:
            super().keyPressEvent(event)


class SongDescription(QWidget):
    changed = Signal(str)
    undo_requested = Signal()
    redo_requested = Signal()

    def __init__(self, text: str, *, footer: bool = False):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.caption = QLabel("Footer")
        self.caption.setObjectName("footerCaption")
        self.is_footer = footer
        layout.addWidget(self.caption)
        self.caption.setVisible(footer and bool(text))
        self.add_button = QToolButton()
        self.add_button.setText("+ Add footer" if footer else "+ Add description")
        self.add_button.setObjectName("addFooter" if footer else "addDescription")
        self.add_button.setAccessibleName("Add song footer" if footer else "Add song description")
        layout.addWidget(self.add_button, alignment=Qt.AlignmentFlag.AlignLeft)
        self.editor = DescriptionEdit(text, footer=footer)
        layout.addWidget(self.editor)
        self.editor.textChanged.connect(lambda: self.changed.emit(self.editor.toPlainText()))
        self.editor.undo_requested.connect(self.undo_requested.emit)
        self.editor.redo_requested.connect(self.redo_requested.emit)
        self.editor.editing_finished.connect(self.collapse_if_empty)
        self.add_button.clicked.connect(self.expand)
        self.editor.setVisible(bool(text))
        self.add_button.setVisible(not text)

    def expand(self):
        self.add_button.hide()
        self.caption.setVisible(self.is_footer)
        self.editor.show()
        self.editor.setFocus(Qt.FocusReason.MouseFocusReason)

    def collapse_if_empty(self):
        if not self.editor.toPlainText():
            self.editor.hide()
            self.caption.hide()
            self.add_button.show()
