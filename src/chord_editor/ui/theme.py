"""Shared light and dark colors for stylesheets and custom painting."""

import re

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication
from chord_editor.settings import create_settings


# Stable color keys are shared by stylesheets and custom-painted controls.
# Reference swatches sampled from the supplied misty mountain palette.
ICE_BLUE = "#e8f5fd"
PALE_BLUE = "#cce1ef"
MIST_BLUE = "#9bc0da"
SKY_BLUE = "#689ec2"
DEEP_BLUE = "#1b5b7e"

LIGHT_COLORS = {
    "#f3f4f6": "#f1f8fc", "#182230": "#203b4b", "#ffffff": "#ffffff",
    "#667085": "#506d7e", "#145b48": DEEP_BLUE, "#e4e7ec": PALE_BLUE,
    "#98a2b3": SKY_BLUE, "#344054": "#1b4056", "#e9eeeb": PALE_BLUE,
    "#d1dbd5": MIST_BLUE, "#47564d": "#3e6177", "#f6faf8": ICE_BLUE,
    "#e2f3eb": PALE_BLUE, "#b6dbca": MIST_BLUE, "#e0e7e2": "#bed6e6",
    "#edf7f2": ICE_BLUE, "#98b8ac": SKY_BLUE, "#d7ebe1": MIST_BLUE,
    "#aab3ad": "#8da6b5", "#243c30": DEEP_BLUE, "#438d6a": SKY_BLUE,
    "#c7d0cb": PALE_BLUE, "#26a6ba": SKY_BLUE, "#dce3df": "#bed6e6",
    "#0d4637": "#124762", "#81958b": "#7f9bab", "#dfe5e1": PALE_BLUE,
    "#cbd5ce": MIST_BLUE, "#e5f1ea": "#dfedf6", "#fce8e6": "#fce8e6",
    "#dba39d": "#dba39d", "#e1f0e8": "#dfedf6", "#92b9a5": MIST_BLUE,
    "#a0afa5": SKY_BLUE, "#f6f8f7": ICE_BLUE, "#963b32": "#963b32",
    "#fff0ed": "#fff0ed", "#edc0b9": "#edc0b9", "#f4d0cb": "#f4d0cb",
    "#356b55": DEEP_BLUE, "#cce8d9": MIST_BLUE, "#548369": SKY_BLUE,
    "#e6f1eb": ICE_BLUE, "#8aaf9a": SKY_BLUE, "#dce4df": "#bed6e6",
    "#49ae7b": MIST_BLUE, "#238356": SKY_BLUE, "#b42318": "#b42318",
}

DARK_COLORS = {
    "#f3f4f6": "#1c2025", "#182230": "#e7edf2", "#ffffff": "#262d34",
    "#667085": "#afbdc9", "#145b48": MIST_BLUE, "#e4e7ec": "#36414b",
    "#98a2b3": SKY_BLUE, "#344054": "#14171b", "#e9eeeb": "#22282e",
    "#d1dbd5": "#485661", "#47564d": PALE_BLUE, "#f6faf8": "#303c46",
    "#e2f3eb": "#2b414f", "#b6dbca": SKY_BLUE, "#e0e7e2": "#3c4954",
    "#edf7f2": "#303c46", "#98b8ac": SKY_BLUE, "#d7ebe1": "#385365",
    "#aab3ad": "#768591", "#243c30": "#2b414f", "#438d6a": MIST_BLUE,
    "#c7d0cb": "#485661", "#26a6ba": MIST_BLUE, "#dce3df": "#3c4954",
    "#0d4637": PALE_BLUE, "#81958b": "#485661", "#dfe5e1": "#14171b",
    "#cbd5ce": "#3c4954", "#e5f1ea": "#2b414f", "#fce8e6": "#512d30",
    "#dba39d": "#a75f60", "#e1f0e8": "#2b414f", "#92b9a5": SKY_BLUE,
    "#a0afa5": SKY_BLUE, "#f6f8f7": "#2a343d", "#963b32": "#ffb4ab",
    "#fff0ed": "#42282c", "#edc0b9": "#965356", "#f4d0cb": "#65383b",
    "#356b55": MIST_BLUE, "#cce8d9": "#385365", "#548369": MIST_BLUE,
    "#e6f1eb": "#303c46", "#8aaf9a": SKY_BLUE, "#dce4df": "#3c4954",
    "#49ae7b": MIST_BLUE, "#238356": MIST_BLUE, "#b42318": "#ffb4ab",
}


def theme_color(light_color: str) -> QColor:
    """Resolve a painted color using the currently applied application theme."""
    app = QApplication.instance()
    dark = app is not None and app.property("darkMode") is True
    colors = DARK_COLORS if dark else LIGHT_COLORS
    return QColor(colors.get(light_color, light_color))


def apply_theme(app: QApplication, dark: bool | None = None) -> None:
    if dark is None:
        dark = create_settings().value("appearance/darkMode", False, type=bool)
    app.setProperty("darkMode", dark)
    app.styleHints().setColorScheme(Qt.ColorScheme.Dark if dark else Qt.ColorScheme.Light)
    if app.style().objectName().lower() != "fusion":
        app.setStyle("Fusion")
    palette = QPalette()
    colors = {
        QPalette.ColorRole.Window: "#f3f4f6",
        QPalette.ColorRole.WindowText: "#182230",
        QPalette.ColorRole.Base: "#ffffff",
        QPalette.ColorRole.AlternateBase: "#f3f4f6",
        QPalette.ColorRole.Text: "#182230",
        QPalette.ColorRole.Button: "#ffffff",
        QPalette.ColorRole.ButtonText: "#182230",
        QPalette.ColorRole.PlaceholderText: "#667085",
        QPalette.ColorRole.Highlight: "#145b48",
        QPalette.ColorRole.HighlightedText: "#ffffff",
        QPalette.ColorRole.ToolTipBase: "#182230",
        QPalette.ColorRole.ToolTipText: "#ffffff",
        QPalette.ColorRole.Link: "#145b48",
        QPalette.ColorRole.LinkVisited: "#145b48",
        QPalette.ColorRole.Light: "#ffffff",
        QPalette.ColorRole.Midlight: "#e4e7ec",
        QPalette.ColorRole.Mid: "#98a2b3",
        QPalette.ColorRole.Dark: "#667085",
        QPalette.ColorRole.Shadow: "#344054",
    }
    for role, value in colors.items():
        palette.setColor(role, theme_color(value))
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.WindowText,
                 QPalette.ColorRole.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, theme_color("#667085"))
    if dark:
        palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#1c2025"))
        palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#262d34"))
        palette.setColor(QPalette.ColorRole.ToolTipText, QColor("#e8f5fd"))
    app.setPalette(palette)
    stylesheet = """
        QWidget#workspaceNavigation { background: #e9eeeb; border-bottom: 1px solid #d1dbd5; }
        QTabBar#sessionTabs::tab { color: #47564d; background: #e9eeeb; height: 34px; padding: 0 12px; margin: 0; min-width: 120px; max-width: 220px; border: 1px solid transparent; border-radius: 5px; }
        QTabBar#sessionTabs::tab:selected { color: #145b48; background: #ffffff; }
        QTabBar#sessionTabs::tab:hover { background: #f6faf8; }
        QToolButton#tabClose { background: transparent; border: 0; border-radius: 4px; padding: 0; }
        QToolButton#tabClose:hover { background: #e2f3eb; }
        QToolButton#homeButton { background: transparent; border: 1px solid transparent; border-radius: 5px; }
        QToolButton#homeButton:checked, QToolButton#homeButton:hover { background: #ffffff; border-color: #b6dbca; }
        QFrame#editorControls { background: #ffffff; border: 1px solid #e0e7e2; border-radius: 10px; }
        QFrame#toolbarDivider { background: #e0e7e2; border: 0; }
        QLabel#toolbarCaption { color: #667085; background: transparent; font-size: 11px; }
        QLineEdit#songKey { color: #182230; background: #ffffff; border: 1px solid #d1dbd5; border-radius: 4px; padding: 4px 6px; }
        QToolButton#backButton, QToolButton#optionToggle { background: #ffffff; border: 1px solid #d1dbd5; border-radius: 5px; }
        QToolButton#backButton:hover, QToolButton#optionToggle:hover { background: #edf7f2; border-color: #98b8ac; }
        QToolButton#optionToggle:checked { background: #d7ebe1; border: 1px solid #145b48; }
        QToolButton#sliderStep { color: #47564d; background: transparent; border: 0; font-size: 18px; padding: 0; }
        QToolButton#sliderStep:hover { color: #145b48; background: #edf7f2; border-radius: 4px; }
        QToolButton#transposeBlocker { background: transparent; border: 0; }
        QToolButton#sliderStep:disabled { color: #aab3ad; }
        QLabel#toast { color: #ffffff; background: #243c30; border-radius: 8px; padding: 11px 18px; font-size: 13px; }
        QLineEdit#inlineChordEditor { color: #145b48; background: #ffffff; border: 1px solid #438d6a; border-radius: 4px; padding: 1px 5px; font-weight: bold; }
        QLabel#sliderValue { color: #47564d; font-size: 11px; }
        QSlider#stepSlider { padding: 0 9px; }
        QSlider#stepSlider::groove:horizontal { height: 6px; background: #c7d0cb; border-radius: 3px; }
        QSlider#stepSlider::sub-page:horizontal { background: #26a6ba; border-radius: 3px; }
        QSlider#stepSlider::handle:horizontal { background: #ffffff; border: 2px solid #26a6ba; width: 14px; margin: -6px 0; border-radius: 9px; }
        QToolButton#editorTool { background: transparent; border: 1px solid transparent; border-radius: 5px; }
        QToolButton#editorTool:hover { background: #edf7f2; border-color: #b6dbca; }
        QToolButton#editorTool:pressed { background: #d7ebe1; }
        QListWidget#recentSongs { color: #182230; background: #ffffff; border: 1px solid #dce3df; border-radius: 5px; }
        QListWidget#recentSongs::item { padding: 1px 4px; }
        QListWidget#recentSongs::item:selected { color: #145b48; background: #e2f3eb; }
        QLabel#recentHeading { color: #667085; }
        QLabel#exportHeading { color: #182230; font-size: 21px; font-weight: bold; }
        QPushButton#exportPrimary { color: #ffffff; background: #145b48; border: 0; border-radius: 6px; font-size: 16px; font-weight: bold; padding: 10px; }
        QPushButton#exportPrimary:hover { background: #0d4637; }
        QPushButton#exportPrimary:disabled { color: #e4e7ec; background: #81958b; }
        QScrollArea#paperPreview { background: #dfe5e1; border: 1px solid #cbd5ce; border-radius: 6px; }
        QMainWindow, QScrollArea { background: #f3f4f6; }
        QWidget#songPage { background: #f3f4f6; }
        QFrame#sectionCard { background: transparent; border: 1px solid transparent; border-radius: 0; }
        QFrame#sectionCard[moving="true"] { background: #e5f1ea; border-radius: 5px; }
        QFrame#sectionCard[remove_hover="true"] { background: #fce8e6; border-color: #dba39d; border-radius: 4px; }
        QFrame#sectionCard[remove_hover="true"] QFrame#lyricRow { background: transparent; border-color: transparent; }
        QFrame#lyricRow { background: transparent; border: 1px solid transparent; border-radius: 4px; }
        QFrame#lyricRow[selected="true"] { background: #e1f0e8; border-color: #92b9a5; }
        QFrame#lyricRow[remove_hover="true"] { background: #fce8e6; border-color: #dba39d; }
        QToolButton#dragHandle { color: #a0afa5; background: transparent; border: 0; padding: 0; font-size: 17px; }
        QToolButton#dragHandle:hover { color: #145b48; background: #e2f3eb; border-radius: 3px; }
        QLineEdit#songTitle {
            background: transparent; border: 0; color: #182230;
            font-size: 25px; font-weight: bold; padding: 0 4px;
        }
        QLineEdit#sectionHeader {
            background: transparent; border: 0; color: #145b48;
            font-size: 15px; font-weight: bold; padding: 2px 4px;
        }
        QLineEdit#sectionHeader:focus { background: #edf7f2; border-radius: 4px; }
        QLineEdit#lyricText {
            color: #182230; background: transparent; border: 1px solid transparent;
            border-radius: 3px; font-size: 16px; padding: 0 3px;
        }
        QLineEdit#lyricText:hover { background: #f6f8f7; }
        QLineEdit#lyricText:focus { background: #f6faf8; border-color: #98b8ac; }
        QFrame#lyricRow[remove_hover="true"] QLineEdit#lyricText { background: transparent; border-color: transparent; }
        QFrame#sectionCard[remove_hover="true"] QLineEdit#lyricText,
        QFrame#sectionCard[remove_hover="true"] QLineEdit#sectionHeader { background: transparent; border-color: transparent; }
        QLabel#sheetHint, QLabel#lineCount { color: #667085; font-size: 12px; }
        QTextEdit#songDescription, QTextEdit#songFooter {
            color: #667085; background: transparent; font-size: 14px;
            border: 1px solid transparent; border-radius: 4px; padding: 4px;
        }
        QTextEdit#songDescription:hover, QTextEdit#songFooter:hover { background: #f6f8f7; }
        QTextEdit#songDescription:focus, QTextEdit#songFooter:focus { background: #ffffff; border-color: #98b8ac; }
        QToolButton#addDescription, QToolButton#addFooter { color: #667085; background: transparent; border: 0; padding: 3px; }
        QToolButton#addDescription:hover, QToolButton#addFooter:hover { color: #145b48; background: #edf7f2; }
        QFrame#songFooterRule { background: #dce3df; border: 0; }
        QLabel#footerCaption { color: #667085; font-size: 12px; }
        QLabel#performanceNote { color: #667085; font-size: 12px; font-style: italic; }
        QLabel#sourceError { color: #963b32; background: #fff0ed; padding: 10px 16px; border-top: 1px solid #edc0b9; }
        QFrame#recentSongRow { background: transparent; border: 1px solid transparent; border-radius: 4px; }
        QFrame#recentSongRow[remove_hover="true"] { background: #fce8e6; border-color: #dba39d; }
        QToolButton#removeItem, QToolButton#removeRecent { background: transparent; border: 1px solid transparent; border-radius: 4px; padding: 0; }
        QToolButton#removeItem:hover, QToolButton#removeRecent:hover { background: #fce8e6; border-color: #dba39d; }
        QToolButton#removeItem:pressed, QToolButton#removeRecent:pressed { background: #f4d0cb; }
        QToolButton#insertSection { color: #356b55; background: #f3f4f6; border: 1px solid transparent; border-radius: 4px; font-size: 11px; padding: 0 4px; }
        QToolButton#insertSection:hover { background: #e2f3eb; border-color: #b6dbca; }
        QToolButton#insertSection:pressed { background: #cce8d9; }
        QToolButton#insertLine { color: #145b48; background: #e2f3eb; border: 1px solid #b6dbca; border-radius: 4px; }
        QToolButton#insertLine:hover { background: #cce8d9; border-color: #548369; }
        QToolBar { spacing: 8px; padding: 10px; background: #ffffff; }
        QMenuBar, QMenu, QStatusBar { color: #182230; background: #f3f4f6; }
        QMenuBar::item:selected, QMenu::item:selected {
            color: #ffffff; background: #145b48;
        }
        QMenu::item:disabled { color: #667085; }
        QPushButton { color: #182230; padding: 5px 10px; }
        QPushButton#startChoice {
            font-size: 16px; color: #182230; background: #ffffff;
            border: 1px solid #98b8ac; border-radius: 10px;
        }
        QPushButton#startChoice:hover { background: #edf7f2; border-color: #145b48; }
        QPushButton#startChoice[fileDragActive="true"] { background: #edf7f2; border: 2px solid #145b48; }
        QPushButton#startChoice:pressed { background: #d7ebe1; }
        QPushButton#startChoice:focus { border: 2px solid #145b48; }
        QPushButton#startBlank { color: #145b48; background: transparent; }
        QPushButton#startBlank:hover { background: #e2f3eb; }
        QPushButton#chord {
            color: #145b48; background: #e2f3eb; border: 1px solid #b6dbca;
            border-radius: 4px; font-weight: bold; padding: 0 4px;
        }
        QPushButton#chord:hover { background: #cce8d9; }
        QLabel#section { color: #145b48; font-size: 16px; font-weight: bold; }
        QLineEdit, QPlainTextEdit {
            color: #182230; background: #ffffff;
            selection-color: #ffffff; selection-background-color: #145b48;
        }
        QToolButton#sourceToggle { background: transparent; border: 1px solid transparent; border-radius: 5px; }
        QToolButton#sourceToggle:hover { background: #edf7f2; border-color: #b6dbca; }
        QToolButton#sourceToggle:checked { background: #d7ebe1; border-color: #145b48; }
        QToolButton#sourceToggle:focus { border-color: #145b48; }
        QToolTip { color: #ffffff; background: #182230; border: 1px solid #344054; }
    """
    stylesheet += """
        QToolButton#themeToggle, QToolButton#aboutButton { background: transparent; border: 1px solid transparent; border-radius: 5px; }
        QToolButton#themeToggle:hover, QToolButton#aboutButton:hover { background: #edf7f2; border-color: #b6dbca; }
        QToolButton#themeToggle:focus { border-color: #145b48; }
        QLabel#startTitle { font-size: 32px; font-weight: bold; color: #145b48; }
        QLabel#aboutTitle { font-size: 24px; font-weight: bold; color: #145b48; }
        QLabel#startSubtitle { color: #667085; font-size: 15px; margin-bottom: 20px; }
        QLabel#chordGhost { color: #145b48; background: #e2f3eb; border: 1px dashed #438d6a; border-radius: 4px; padding: 3px 8px; font-weight: bold; }
        QFrame#dropIndicator { background: #438d6a; border: 0; }
    """
    colors = DARK_COLORS if dark else LIGHT_COLORS
    stylesheet = re.sub(r"#[0-9a-fA-F]{6}", lambda match: colors.get(match[0], match[0]), stylesheet)
    if dark:
        stylesheet += """
            QTabBar#sessionTabs::tab:selected, QTabBar#sessionTabs::tab:selected:hover { background: #35414d; }
            QLineEdit, QPlainTextEdit { selection-color: #1c2025; }
            QMenuBar::item:selected, QMenu::item:selected, QPushButton#exportPrimary { color: #1c2025; }
            QLabel#toast { color: #e8f5fd; }
            QToolTip { color: #e8f5fd; background: #262d34; border-color: #485661; }
        """
    app.setStyleSheet(stylesheet)
    for widget in app.allWidgets():
        widget.update()
