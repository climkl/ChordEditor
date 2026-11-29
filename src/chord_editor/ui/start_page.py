"""The entry screen, before a document is opened or imported."""

from PySide6.QtCore import Qt, Signal
from pathlib import Path

from PySide6.QtWidgets import QLabel, QListWidget, QListWidgetItem, QPushButton, QVBoxLayout, QWidget


from chord_editor import __version__


class StartPage(QWidget):
    open_requested = Signal()
    import_requested = Signal()
    new_requested = Signal()
    recent_requested = Signal(str)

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
        self.import_button = QPushButton("Import text document\nText or Word · .txt / .docx")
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
        layout.addWidget(self.recent_label, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.recent_list = QListWidget()
        self.recent_list.setObjectName("recentSongs")
        self.recent_list.setFixedSize(430, 110)
        self.recent_list.itemClicked.connect(lambda item: self.recent_requested.emit(item.data(Qt.ItemDataRole.UserRole)))
        layout.addWidget(self.recent_list, alignment=Qt.AlignmentFlag.AlignHCenter)
        self.set_recent_files([])
        layout.addStretch()
        self.version_label = QLabel(f"Version {__version__}")
        self.version_label.setObjectName("appVersion")
        self.version_label.setStyleSheet("color: #667085; font-size: 12px;")
        layout.addWidget(self.version_label, alignment=Qt.AlignmentFlag.AlignHCenter)

    def reset_selection(self):
        self.recent_list.clearSelection()
        self.recent_list.setCurrentRow(-1)
        self.setFocus(Qt.FocusReason.OtherFocusReason)

    def set_recent_files(self, paths):
        self.recent_list.clear()
        for filename in paths:
            item = QListWidgetItem(Path(filename).name)
            item.setData(Qt.ItemDataRole.UserRole, filename)
            self.recent_list.addItem(item)
        self.recent_label.setVisible(bool(paths))
        self.recent_list.setVisible(bool(paths))
