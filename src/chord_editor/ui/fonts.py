"""Bundled OFL fonts, registered with Qt without system installation."""

from importlib.resources import files

from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication

from chord_editor.domain.preferences import get_preference

FONT_CHOICES = (
    "System default", "Inter", "Lato", "Noto Sans", "Noto Serif",
    "Open Sans", "Source Sans 3",
)
_loaded = False


def load_bundled_fonts():
    # Bundle static faces: Qt's Windows PDF backend aliases variable weights.
    global _loaded
    if _loaded:
        return
    root = files("chord_editor").joinpath("assets", "fonts")
    for folder in root.iterdir():
        if folder.is_dir():
            for font in folder.iterdir():
                if font.name.endswith(".ttf"):
                    font_id = QFontDatabase.addApplicationFont(str(font))
                    if font_id < 0:
                        raise RuntimeError(f"Could not load bundled font: {font.name}")
    _loaded = True


def selected_font(song):
    value = get_preference(song, "font", "System default")
    return value if value in FONT_CHOICES else "System default"


def font_family(song):
    load_bundled_fonts()
    selected = selected_font(song)
    return QApplication.font().family() if selected == "System default" else selected
