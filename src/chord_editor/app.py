"""Desktop entry point."""

import sys

from PySide6.QtWidgets import QApplication

from chord_editor.ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setOrganizationName("ChordEditor")
    app.setApplicationName("ChordEditor")
    app.setApplicationDisplayName("Chord Editor")
    window = MainWindow()
    window.show()
    return app.exec()
