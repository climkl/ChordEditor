"""The entry screen, before a document is opened or imported."""

from PySide6.QtCore import QSize, Qt, Signal
from pathlib import Path

from PySide6.QtGui import QColor

from PySide6.QtWidgets import QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QToolButton, QVBoxLayout, QWidget

from chord_editor.ui.icons import toolbar_icon


class StartPage(QWidget):
    open_requested = Signal()
    import_requested = Signal()
    new_requested = Signal()
    recent_requested = Signal(str)
    refresh_requested = Signal()

    def __init__(self):
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(60, 50, 60, 50)
        layout.setSpacing(16)
        layout.addStretch()
        title = QLabel("ChordEditor")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 32px; font-weight: bold; color: #145b48;")
        layout.addWidget(title)
        subtitle = QLabel("Open a chord sheet or bring in lyrics to get started.")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("color: #667085; font-size: 15px; margin-bottom: 20px;")
        layout.addWidget(subtitle)
        self.open_button = QPushButton("Open existing file\nChordPro · .cho / .chopro / .chordpro")
        self.import_button = QPushButton("Import document\nPDF, Text or Word · .pdf / .txt / .docx")
        for button, signal in ((self.open_button, self.open_requested),
                               (self.import_button, self.import_requested)):
            button.setMinimumSize(430, 80)
            button.setObjectName("startChoice")
            button.clicked.connect(lambda checked=False, target=signal: target.emit())
            layout.addWidget(button, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.new_button = QPushButton("Or start a blank song")
        self.new_button.setObjectName("startBlank")
        self.new_button.setFlat(True)
        self.new_button.clicked.connect(lambda checked=False: self.new_requested.emit())
        layout.addWidget(self.new_button, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.recent_label = QLabel("Recent songs")
        self.recent_label.setObjectName("recentHeading")
        recent_header = QWidget()
        recent_header.setFixedWidth(430)
        recent_row = QHBoxLayout(recent_header)
        recent_row.setContentsMargins(0, 0, 0, 0)
        recent_row.addWidget(self.recent_label)
        recent_row.addStretch()
        self.refresh_button = QToolButton()
        self.refresh_button.setObjectName("editorTool")
        self.refresh_button.setIcon(toolbar_icon("refresh"))
        self.refresh_button.setIconSize(QSize(20, 20))
        self.refresh_button.setFixedSize(30, 30)
        self.refresh_button.setToolTip("Refresh recent songs and recheck file availability")
        self.refresh_button.setAccessibleName("Refresh recent songs")
        self.refresh_button.clicked.connect(lambda checked=False: self.refresh_requested.emit())
        recent_row.addWidget(self.refresh_button)
        layout.addWidget(recent_header, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.recent_list = QListWidget()
        self.recent_list.setObjectName("recentSongs")
        self.recent_list.setFixedSize(430, 110)
        self.recent_list.itemClicked.connect(lambda item: self.recent_requested.emit(item.data(Qt.ItemDataRole.UserRole)))
        layout.addWidget(self.recent_list, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.set_recent_files([])
        layout.addStretch()

    def reset_selection(self):
        self.recent_list.clearSelection()
        self.recent_list.setCurrentRow(-1)
        self.setFocus(Qt.FocusReason.OtherFocusReason)

    def set_recent_files(self, paths):
        self.recent_list.clear()
        for filename in paths:
            item = QListWidgetItem(Path(filename).name)
            item.setData(Qt.ItemDataRole.UserRole, filename)
            if Path(filename).is_file():
                item.setToolTip(filename)
            else:
                item.setText(f"{Path(filename).name} (missing)")
                item.setForeground(QColor("#b42318"))
                item.setToolTip(f"File not found\n{filename}")
            self.recent_list.addItem(item)
        self.recent_list.setVisible(bool(paths))
