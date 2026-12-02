"""Workspace navigation: Home, independent song tabs, opening and importing."""

from pathlib import Path

from PySide6.QtCore import QEvent, QSignalBlocker, QSize, QStandardPaths, Qt
from PySide6.QtGui import QAction, QCloseEvent, QKeySequence
from PySide6.QtWidgets import (
    QApplication, QFileDialog, QHBoxLayout, QMainWindow, QStackedWidget,
    QTabBar, QToolButton, QVBoxLayout, QWidget, QMessageBox,
)

from chord_editor.services import chordpro, song_files, text_import, pdf_import, sample_songs
from chord_editor.domain.preferences import set_preference
from chord_editor.ui.editor_session import EditorSession
from chord_editor.ui.icons import toolbar_icon
from chord_editor.ui.start_page import StartPage
from chord_editor.ui.session_tabs import SessionTabs
from chord_editor.ui.navigation_guard import NavigationClickGuard
from chord_editor.ui.about_dialog import AboutDialog
from chord_editor.ui.theme import apply_theme
from chord_editor.ui.toast import Toast
from chord_editor.settings import create_settings
from chord_editor.settings import portable_directory, stored_recent_path, recent_file_path


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.resize(1080, 760)
        self.settings = create_settings()
        apply_theme(QApplication.instance(), self.settings.value("appearance/darkMode", False, type=bool))
        self._state_before_fullscreen = Qt.WindowState.WindowNoState
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        navigation = QWidget()
        navigation.setObjectName('workspaceNavigation')
        navigation.installEventFilter(self)
        navigation.setToolTip('Double-click empty space to toggle fullscreen (F11)')
        row = QHBoxLayout(navigation)
        row.setContentsMargins(8, 8, 8, 8)
        row.setSpacing(8)
        self.home_button = QToolButton()
        self.home_button.setObjectName('homeButton')
        self.home_button.setIcon(toolbar_icon('home'))
        self.home_button.setIconSize(QSize(23, 23))
        self.home_button.setFixedSize(36, 36)
        self.home_button.setCheckable(True)
        self.home_button.setToolTip('Home — open, import, or create a song')
        self.home_button.setAccessibleName('Home')
        self.home_button.clicked.connect(self.return_to_start)
        row.addWidget(self.home_button)
        self.session_tabs = SessionTabs()
        self.session_tabs.installEventFilter(self)
        self.session_tabs.setObjectName('sessionTabs')
        self.session_tabs.setTabsClosable(True)
        self.session_tabs.setMovable(True)
        self.session_tabs.setExpanding(False)
        self.session_tabs.setFixedHeight(36)
        self.session_tabs.setDrawBase(False)
        self.session_tabs.setElideMode(Qt.TextElideMode.ElideRight)
        self.session_tabs.currentChanged.connect(self.activate_session)
        self.session_tabs.tabBarClicked.connect(self.activate_session)
        self.session_tabs.tabCloseRequested.connect(self.close_session)
        row.addWidget(self.session_tabs, 1)
        self.theme_button = QToolButton()
        self.theme_button.setObjectName('themeToggle')
        self.theme_button.setIconSize(QSize(23, 23))
        self.theme_button.setFixedSize(36, 36)
        self.theme_button.setCheckable(True)
        self.theme_button.setChecked(QApplication.instance().property("darkMode") is True)
        self.theme_button.clicked.connect(self.toggle_theme)
        self.update_theme_button()
        row.addWidget(self.theme_button)
        self.about_button = QToolButton()
        self.about_button.setObjectName('aboutButton')
        self.about_button.setIcon(toolbar_icon('about'))
        self.about_button.setIconSize(QSize(23, 23))
        self.about_button.setFixedSize(36, 36)
        self.about_button.setToolTip('About Chord Editor')
        self.about_button.setAccessibleName('About Chord Editor')
        self.about_button.clicked.connect(self.show_about)
        row.addWidget(self.about_button)
        self.about_dialog = None
        layout.addWidget(navigation)
        self.pages = QStackedWidget()
        self.navigation_guard = NavigationClickGuard(self.pages)
        self.start_page = StartPage()
        self.toast = Toast(self.start_page)
        self.pages.addWidget(self.start_page)
        layout.addWidget(self.pages, 1)
        self.setCentralWidget(root)
        self.start_page.open_requested.connect(self.open_song)
        self.start_page.import_requested.connect(self.import_text)
        self.start_page.open_file_dropped.connect(lambda path: self.open_song(path=Path(path)))
        self.start_page.import_file_dropped.connect(lambda path: self.import_text(path=Path(path)))
        self.start_page.new_requested.connect(self.new_song)
        self.start_page.refresh_requested.connect(self.refresh_recents)
        self.start_page.remove_recent_requested.connect(self.remove_recent)
        self.start_page.recent_requested.connect(lambda filename: self.open_song(path=Path(filename)))
        for label, shortcut, callback in (
            ('New song', QKeySequence.StandardKey.New, self.new_song),
            ('Home', QKeySequence('Alt+Home'), self.return_to_start),
            ('Toggle fullscreen', QKeySequence('F11'), self.toggle_fullscreen),
            ('Open song', QKeySequence.StandardKey.Open, self.open_song),
            ('Close song', QKeySequence('Ctrl+W'), self.close_active_session),
            ('Save song', QKeySequence.StandardKey.Save, lambda: self.run_active('save_song')),
            ('Save song as', QKeySequence.StandardKey.SaveAs, lambda: self.run_active('save_song', save_as=True)),
            ('Undo', QKeySequence.StandardKey.Undo, lambda: self.run_active('undo')),
            ('Redo', QKeySequence('Ctrl+Shift+Z'), lambda: self.run_active('redo')),
            ('Redo', QKeySequence('Ctrl+Y'), lambda: self.run_active('redo')),
        ):
            action = QAction(label, self)
            action.setShortcut(shortcut)
            action.triggered.connect(callback)
            self.addAction(action)
        self.initialize_recents()
        self.refresh_recents()
        self.return_to_start()

    def update_theme_button(self) -> None:
        dark = self.theme_button.isChecked()
        self.theme_button.setIcon(toolbar_icon("sun" if dark else "moon"))
        label = "Switch to light mode" if dark else "Switch to dark mode"
        self.theme_button.setToolTip(label)
        self.theme_button.setAccessibleName(label)

    def toggle_theme(self, dark: bool) -> None:
        apply_theme(QApplication.instance(), dark)
        self.settings.setValue("appearance/darkMode", dark)
        self.update_theme_button()
        self.refresh_recents()

    def toggle_fullscreen(self) -> None:
        if self.isFullScreen():
            self.setWindowState(self._state_before_fullscreen)
        else:
            self._state_before_fullscreen = self.windowState()
            self.showFullScreen()

    def eventFilter(self, watched, event):
        if (event.type() == QEvent.Type.MouseButtonDblClick
                and event.button() == Qt.MouseButton.LeftButton
                and (watched.objectName() == 'workspaceNavigation'
                     or (watched is self.session_tabs
                         and self.session_tabs.tabAt(event.position().toPoint()) < 0))):
            self.toggle_fullscreen()
            event.accept()
            return True
        return super().eventFilter(watched, event)

    def keyPressEvent(self, event):
        # Let editors and active drags handle Escape first.
        if event.key() == Qt.Key.Key_Escape and self.isFullScreen():
            self.toggle_fullscreen()
            event.accept()
        else:
            super().keyPressEvent(event)

    def show_about(self):
        if self.about_dialog is None:
            self.about_dialog = AboutDialog(self)
        self.about_dialog.show()
        self.about_dialog.raise_()
        self.about_dialog.activateWindow()

    def sessions(self):
        return [self.session_tabs.tabData(index) for index in range(self.session_tabs.count())]

    def active_session(self):
        page = self.pages.currentWidget()
        return page if isinstance(page, EditorSession) else None

    def run_active(self, method, **kwargs):
        session = self.active_session()
        if session:
            getattr(session, method)(**kwargs)

    def return_to_start(self):
        changed_page = self.pages.currentWidget() is not self.start_page
        self.pages.setCurrentWidget(self.start_page)
        if changed_page:
            self.navigation_guard.start()
        self.start_page.reset_selection()
        self.home_button.setChecked(True)
        self.session_tabs.set_home_active(True)
        self.setWindowTitle('Chord Editor — Home')

    def activate_session(self, index):
        if index < 0:
            return
        session = self.session_tabs.tabData(index)
        if session is None:
            return
        leaving_home = self.pages.currentWidget() is self.start_page
        self.pages.setCurrentWidget(session)
        if leaving_home:
            # Showing an editor can take time to lay out. Protect the full
            # double-click interval after it appears, not while it loads.
            self.navigation_guard.start()
        self.home_button.setChecked(False)
        self.session_tabs.set_home_active(False)
        self.update_session_title(session)

    def update_session_title(self, session):
        name = session.display_name()
        label = ('* ' if session.dirty else '') + name
        for index in range(self.session_tabs.count()):
            if self.session_tabs.tabData(index) is session:
                self.session_tabs.setTabText(index, label)
                break
        if self.active_session() is session:
            self.setWindowTitle(f'{label} — Chord Editor')

    def load_document(self, source, path=None, *, imported=False):
        if imported:
            song = chordpro.loads(source)
            set_preference(song, "font", "Noto Sans")
            set_preference(song, "export", {"text_weight": "light"})
            source = chordpro.dumps(song)
        session = EditorSession(source, path, imported=imported)
        # The workspace routes shortcuts even when focus is on the tab bar.
        for action in session.editor_actions.values():
            action.setShortcuts([])
        session.title_changed.connect(lambda: self.update_session_title(session))
        session.file_saved.connect(self.remember)
        self.pages.addWidget(session)
        with QSignalBlocker(self.session_tabs):
            index = self.session_tabs.addTab(session.display_name())
            close = QToolButton(self.session_tabs)
            close.setObjectName("tabClose")
            close.setIcon(toolbar_icon("close"))
            close.setIconSize(QSize(13, 13))
            close.setFixedSize(20, 20)
            close.setAccessibleName("Close song")
            close.clicked.connect(lambda checked=False, item=session: self.close_session(self.sessions().index(item)))
            self.session_tabs.setTabButton(index, QTabBar.ButtonPosition.RightSide, close)
            self.session_tabs.setTabData(index, session)
            self.session_tabs.setCurrentIndex(index)
        self.activate_session(index)
        return session

    def new_song(self):
        return self.load_document('{title: Untitled song}\n{comment: Verse 1}\n', imported=True)

    def open_song(self, checked=False, path=None):
        if path is None:
            filename, _ = QFileDialog.getOpenFileName(self, 'Open ChordPro file', '', 'ChordPro (*.cho *.chopro *.chordpro)')
            if not filename:
                return
            path = Path(filename)
        path = Path(path).resolve()
        for index, session in enumerate(self.sessions()):
            if session.path and session.path.resolve() == path:
                self.session_tabs.setCurrentIndex(index)
                self.activate_session(index)
                return session
        try:
            session = self.load_document(song_files.read_song(path), path)
            self.remember(path)
            return session
        except (OSError, UnicodeError, ValueError) as error:
            QMessageBox.warning(self, 'Could not open song', str(error))

    def import_text(self, checked=False, path=None):
        if path is None:
            filename, _ = QFileDialog.getOpenFileName(self, 'Import document', '',
                                                     'Documents (*.txt *.docx *.pdf);;PDF chord chart (*.pdf);;Text (*.txt);;Word (*.docx)')
            if not filename:
                return
            path = Path(filename)
        try:
            path = Path(path)
            song = pdf_import.import_pdf(path) if path.suffix.lower() == '.pdf' else text_import.import_document(path)
            session = self.load_document(chordpro.dumps(song), imported=True)
            if path.suffix.lower() == '.pdf':
                session.toast.show_message('PDF imported. Review chord positions and retained text before saving.', duration=7000)
            return session
        except (OSError, UnicodeError, ValueError) as error:
            QMessageBox.warning(self, 'Could not import document', str(error))

    def initialize_recents(self) -> None:
        if self.settings.contains('recent_files'):
            return
        portable = portable_directory()
        destination = ((portable / 'ChordEditor-data') if portable else Path(QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppDataLocation))) / 'samples'
        try:
            paths = sample_songs.prepare_samples(destination)
        except OSError as error:
            self.toast.show_message(f'Could not prepare sample songs: {error}')
            return
        self.settings.setValue('recent_files', [stored_recent_path(Path(path)) for path in paths])

    def remember(self, path):
        paths = self.settings.value('recent_files', [], type=list)
        value = stored_recent_path(path)
        self.settings.setValue('recent_files', [value] + [p for p in paths if p != value][:9])
        self.refresh_recents()

    def remove_recent(self, filename: str) -> None:
        paths = self.settings.value('recent_files', [], type=list)
        self.settings.setValue('recent_files', [path for path in paths if recent_file_path(path) != filename])
        self.refresh_recents()
        self.toast.show_message('Removed from recent songs')

    def refresh_recents(self):
        self.settings.sync()
        self.start_page.set_recent_files([recent_file_path(path) for path in
                                         self.settings.value('recent_files', [], type=list)])

    def close_active_session(self):
        session = self.active_session()
        if session:
            self.close_session(self.session_tabs.currentIndex())

    def close_session(self, index):
        session = self.session_tabs.tabData(index)
        if session is None:
            return False
        session.commit_inline_edits()
        was_home = self.active_session() is None
        # Bring the document into view for any save/error prompt.
        if session.dirty:
            self.session_tabs.setCurrentIndex(index)
            self.activate_session(index)
        if not session.confirm_discard():
            return False
        with QSignalBlocker(self.session_tabs):
            self.session_tabs.removeTab(index)
        self.pages.removeWidget(session)
        session.deleteLater()
        if was_home or not self.session_tabs.count():
            self.return_to_start()
        else:
            self.activate_session(self.session_tabs.currentIndex())
        return True

    def closeEvent(self, event: QCloseEvent):
        # Don't remove any tabs until all save/discard prompts are resolved.
        for index, session in enumerate(self.sessions()):
            session.commit_inline_edits()
            if session.dirty:
                self.session_tabs.setCurrentIndex(index)
                self.activate_session(index)
                if not session.confirm_discard():
                    event.ignore()
                    return
        event.accept()
