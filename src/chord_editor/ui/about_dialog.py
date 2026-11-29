"""Application version and creator credit."""

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDialog, QDialogButtonBox, QLabel, QVBoxLayout

from chord_editor import __version__


class AboutDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("About ChordEditor")
        self.setWindowModality(Qt.WindowModality.WindowModal)
        self.setFixedWidth(340)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 24, 24, 20)
        layout.setSpacing(12)
        title = QLabel("ChordEditor")
        title.setStyleSheet("font-size: 24px; font-weight: bold; color: #145b48;")
        self.version_label = QLabel(f"Version {__version__}")
        self.version_label.setObjectName("appVersion")
        for label in (title, self.version_label,
                      QLabel("Created by Christine Lim"), QLabel("For Christian Musicians.")):
            label.setAlignment(Qt.AlignmentFlag.AlignCenter)
            layout.addWidget(label)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
