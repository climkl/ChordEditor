"""Desktop entry point."""

import sys
from pathlib import Path

from PySide6.QtCore import QStandardPaths
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QMessageBox

from chord_editor.diagnostics import diagnostic_logging
from chord_editor.ui.main_window import MainWindow


def main() -> int:
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("ChordEditor.ChordEditor")
    app = QApplication(sys.argv)
    app.setOrganizationName("ChordEditor")
    app.setApplicationName("ChordEditor")
    app.setApplicationDisplayName("Chord Editor")
    app.setWindowIcon(QIcon(str(Path(__file__).parent / "assets" / "icons" / "piano.svg")))
    logs = Path(QStandardPaths.writableLocation(QStandardPaths.StandardLocation.AppLocalDataLocation)) / "logs"
    with diagnostic_logging(logs):
        try:
            window = MainWindow()
        except OSError as error:
            QMessageBox.critical(None, "Could not load settings", str(error))
            return 1
        window.show()
        return app.exec()
