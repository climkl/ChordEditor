"""Persistent per-user settings (the Windows registry on Windows)."""

from PySide6.QtCore import QSettings


def create_settings() -> QSettings:
    return QSettings()
