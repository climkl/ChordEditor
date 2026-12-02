"""Native settings, or settings that travel with a portable app folder."""

from pathlib import Path
import sys

from PySide6.QtCore import QSettings


def app_directory() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def portable_directory() -> Path | None:
    directory = app_directory()
    if (getattr(sys, "frozen", False) or "--portable" in sys.argv
            or (directory / "ChordEditor.ini").is_file()):
        return directory
    return None


def create_settings() -> QSettings:
    directory = portable_directory()
    if directory is None:
        return QSettings()
    filename = directory / "ChordEditor.ini"
    first_run = not filename.exists()
    settings = QSettings(str(filename), QSettings.Format.IniFormat)
    settings.setFallbacksEnabled(False)
    if first_run:
        native = QSettings()
        for key in native.allKeys():
            settings.setValue(key, native.value(key))
        settings.setValue("portable/version", 1)
    settings.sync()
    if settings.status() != QSettings.Status.NoError:
        raise OSError(f"Could not read or write portable settings: {filename}")
    return settings


def stored_recent_path(path: Path) -> str:
    resolved = path.resolve()
    directory = portable_directory()
    if directory is not None and resolved.is_relative_to(directory):
        return str(resolved.relative_to(directory))
    return str(resolved)


def recent_file_path(filename: str) -> str:
    directory = portable_directory()
    if directory is not None and not Path(filename).is_absolute():
        return str(directory / filename)
    return filename
