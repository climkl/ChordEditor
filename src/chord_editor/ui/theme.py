"""An explicit light theme, independent of the operating system's palette."""

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWidgets import QApplication


def apply_theme(app: QApplication) -> None:
    # Native dark palettes otherwise leave white text on our light surfaces.
    app.styleHints().setColorScheme(Qt.ColorScheme.Light)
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
        palette.setColor(role, QColor(value))
    for role in (QPalette.ColorRole.Text, QPalette.ColorRole.WindowText,
                 QPalette.ColorRole.ButtonText):
        palette.setColor(QPalette.ColorGroup.Disabled, role, QColor("#667085"))
    app.setPalette(palette)
    app.setStyleSheet("""
        QWidget#workspaceNavigation { background: #e9eeeb; border-bottom: 1px solid #d1dbd5; }
        QToolButton#helpButton { color: #145b48; background: #ffffff; border: 1px solid #b6dbca; border-radius: 18px; font-size: 21px; font-weight: bold; }
        QToolButton#helpButton:hover { background: #d7ebe1; }
        QToolButton#helpButton:focus { border: 2px solid #145b48; }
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
        QListWidget#recentSongs::item { padding: 5px 10px; }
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
        QLabel#sourceError { color: #963b32; background: #fff0ed; padding: 10px 16px; border-top: 1px solid #edc0b9; }
        QToolButton#removeItem { background: transparent; border: 1px solid transparent; border-radius: 4px; padding: 0; }
        QToolButton#removeItem:hover { background: #fce8e6; border-color: #dba39d; }
        QToolButton#removeItem:pressed { background: #f4d0cb; }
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
    """)
