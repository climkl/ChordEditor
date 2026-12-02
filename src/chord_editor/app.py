"""Desktop entry point."""

import sys

from PySide6.QtWidgets import QApplication, QMessageBox

from chord_editor.ui.main_window import MainWindow


def main() -> int:
    app = QApplication(sys.argv)
    app.setOrganizationName("ChordEditor")
    app.setApplicationName("ChordEditor")
    app.setApplicationDisplayName("Chord Editor")
    try:
        window = MainWindow()
    except OSError as error:
        QMessageBox.critical(None, "Could not load settings", str(error))
        return 1
    window.show()
    return app.exec()
