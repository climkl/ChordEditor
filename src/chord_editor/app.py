"""Desktop entry point."""

import sys

from PySide6.QtWidgets import QApplication

from chord_editor.ui.main_window import MainWindow
from chord_editor.ui.theme import apply_theme


def main() -> int:
    app = QApplication(sys.argv)
    app.setOrganizationName("ChordEditor")
    app.setApplicationName("ChordEditor")
    apply_theme(app)
    window = MainWindow()
    window.show()
    return app.exec()
