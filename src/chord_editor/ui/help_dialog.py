"""Searchable, illustrated help shared by Home and every editor session."""

from html import escape

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QFont, QTextCursor, QTextDocument
from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QSplitter, QTextBrowser, QVBoxLayout,
)

from chord_editor.ui.help_content import TOPICS
from chord_editor.ui.help_diagrams import guide_diagram
from chord_editor.ui.fonts import load_bundled_fonts


class GuideBrowser(QTextBrowser):
    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit_illustration()

    def fit_illustration(self):
        block = self.document().begin()
        while block.isValid():
            fragment = block.begin()
            while not fragment.atEnd():
                item = fragment.fragment()
                if item.charFormat().isImageFormat():
                    image = item.charFormat().toImageFormat()
                    width = max(1, min(640, self.viewport().width() - 40))
                    image.setWidth(width)
                    image.setHeight(width * 172 / 640)
                    cursor = QTextCursor(self.document())
                    cursor.setPosition(item.position())
                    cursor.setPosition(item.position() + item.length(), QTextCursor.MoveMode.KeepAnchor)
                    cursor.setCharFormat(image)
                fragment += 1
            block = block.next()


class HelpDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        load_bundled_fonts()
        self.setFont(QFont('Noto Sans', 10))
        self.setWindowTitle('ChordEditor — Feature guide')
        self.resize(1000, 720)
        self.setMinimumSize(680, 480)
        # Keep document shortcuts inside the guide while it has focus.
        self.setWindowModality(Qt.WindowModality.WindowModal)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(24, 20, 24, 16)
        heading = QLabel('Quick guide')
        heading.setStyleSheet('font-size: 24px; font-weight: bold; color: #145b48;')
        layout.addWidget(heading)
        intro = QLabel('Pick a topic or search below.')
        intro.setWordWrap(True)
        layout.addWidget(intro)
        self.search = QLineEdit()
        self.search.setPlaceholderText('Search features, e.g. drag, key, PDF…')
        self.search.setAccessibleName('Search feature guide')
        self.search.setClearButtonEnabled(True)
        layout.addWidget(self.search)
        self.results = QLabel()
        layout.addWidget(self.results)
        splitter = QSplitter()
        self.topics = QListWidget()
        self.topics.setAccessibleName('Help topics')
        self.topics.addItems([topic.title for topic in TOPICS])
        self.browser = GuideBrowser()
        self.browser.setAccessibleName('Feature explanations and illustrations')
        self.browser.setOpenExternalLinks(False)
        self.browser.document().setDefaultStyleSheet('''
            body { color: #182230; font-family: "Noto Sans"; font-size: 11pt; }
            h1 { color: #145b48; font-size: 20pt; }
            h2 { color: #145b48; font-size: 13pt; margin-top: 22px; }
            p { line-height: 140%; margin-top: 12px; margin-bottom: 12px; }
        ''')
        self.browser.setStyleSheet('QTextBrowser { background: white; border: 1px solid #dce3df; padding: 14px; }')
        for topic in TOPICS:
            self.browser.document().addResource(
                QTextDocument.ResourceType.ImageResource,
                QUrl(f'guide:{topic.diagram}'), guide_diagram(topic.diagram),
            )
        splitter.addWidget(self.topics)
        splitter.addWidget(self.browser)
        splitter.setSizes([220, 720])
        splitter.setCollapsible(0, False)
        splitter.setCollapsible(1, False)
        layout.addWidget(splitter, 1)
        footer = QHBoxLayout()
        hint = QLabel('Esc: close • F1: help')
        footer.addWidget(hint)
        footer.addStretch()
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        footer.addWidget(buttons)
        layout.addLayout(footer)
        self.topics.currentRowChanged.connect(self.show_topic)
        self.search.textChanged.connect(self.filter_topics)
        self.filter_topics('')

    def show_topic(self, index: int):
        if index < 0:
            self.browser.setHtml('<h1>No matching topics</h1><p>Try another word or clear the search.</p>')
            return
        topic = TOPICS[index]
        features = ''.join(f'<p><b>{escape(title)}:</b> {escape(text)}</p>'
                           for title, text in topic.features)
        self.browser.setHtml(
            f'<h1>{escape(topic.title)}</h1>'
            f'<img src="guide:{topic.diagram}" width="640" height="172" '
            f'alt="{escape(topic.title)} illustrated example">{features}'
        )
        self.browser.verticalScrollBar().setValue(0)
        self.browser.fit_illustration()

    def filter_topics(self, text: str):
        words = text.casefold().split()
        visible = []
        for index, topic in enumerate(TOPICS):
            searchable = ' '.join((topic.title, *(value for pair in topic.features for value in pair))).casefold()
            matches = all(word in searchable for word in words)
            self.topics.item(index).setHidden(not matches)
            if matches:
                visible.append(index)
        self.results.setText(f'{len(visible)} of {len(TOPICS)} topics')
        current = self.topics.currentRow()
        selected = current if current in visible else visible[0] if visible else -1
        self.topics.setCurrentRow(selected)
        self.show_topic(selected)
