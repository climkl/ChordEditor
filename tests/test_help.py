"""Help navigation must preserve the active song and unfinished source."""

import os
import unittest

os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from chord_editor.services import chordpro
from chord_editor.ui.help_content import TOPICS
from chord_editor.ui.main_window import MainWindow


class HelpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.window = MainWindow()
        self.window.show()
        self.app.processEvents()

    def tearDown(self):
        if self.window.help_dialog:
            self.window.help_dialog.close()
        for session in self.window.sessions():
            session.dirty = False
        self.window.close()
        self.window.deleteLater()
        self.app.processEvents()

    def test_home_help_closes_and_reopens_without_creating_songs(self):
        self.assertTrue(self.window.help_button.isVisible())
        self.window.help_button.click()
        guide = self.window.help_dialog
        self.assertTrue(guide.isVisible())
        self.assertEqual(guide.topics.count(), len(TOPICS))
        QTest.keyClick(guide, Qt.Key.Key_Escape)
        self.assertFalse(guide.isVisible())
        self.window.help_button.click()
        self.assertIs(self.window.help_dialog, guide)
        self.assertTrue(guide.isVisible())
        self.assertIs(self.window.pages.currentWidget(), self.window.start_page)
        self.assertEqual(self.window.sessions(), [])

    def test_editor_help_preserves_independent_sessions_and_invalid_source(self):
        first = self.window.load_document('[G]First')
        second = self.window.load_document('[C]Second')
        second.source_toggle.click()
        second.source.setPlainText('[unfinished')
        second.source_timer.stop()
        before = (chordpro.dumps(second.song), list(second.history), second.dirty)
        self.window.help_button.click()
        self.window.help_dialog.close()
        self.assertIs(self.window.active_session(), second)
        self.assertEqual(second.source.toPlainText(), '[unfinished')
        self.assertTrue(second.source_toggle.isChecked())
        self.assertEqual((chordpro.dumps(second.song), second.history, second.dirty), before)
        self.assertEqual(chordpro.dumps(first.song), '[G]First')
        self.assertFalse(first.dirty)
        self.assertEqual(len(self.window.sessions()), 2)

    def test_search_matches_explanations_and_recovers_from_no_results(self):
        self.window.show_help()
        guide = self.window.help_dialog
        guide.search.setText('slash bass')
        visible = [i for i in range(guide.topics.count()) if not guide.topics.item(i).isHidden()]
        self.assertEqual([TOPICS[i].title for i in visible], ['Add & move chords', 'Key, transpose & font'])
        self.assertIn('Superscript extensions', guide.browser.toPlainText())
        guide.topics.setCurrentRow(next(i for i, topic in enumerate(TOPICS) if topic.title == 'Key, transpose & font'))
        self.assertIn('Transpose the whole song', guide.browser.toPlainText())
        guide.search.setText('no-such-feature-123')
        self.assertIn('No matching topics', guide.browser.toPlainText())
        guide.search.clear()
        self.assertTrue(all(not guide.topics.item(i).isHidden() for i in range(len(TOPICS))))
        self.assertEqual(guide.topics.currentRow(), 0)

    def test_all_illustrated_topics_fit_a_small_window(self):
        self.window.show_help()
        guide = self.window.help_dialog
        guide.resize(680, 480)
        self.app.processEvents()
        for index, topic in enumerate(TOPICS):
            guide.topics.setCurrentRow(index)
            self.app.processEvents()
            self.assertIn(topic.title, guide.browser.toPlainText())
            self.assertIn(topic.features[-1][0], guide.browser.toPlainText())
            self.assertEqual(guide.browser.horizontalScrollBar().maximum(), 0)

    def test_f1_opens_help_from_home(self):
        self.window.activateWindow()
        self.window.setFocus()
        self.app.processEvents()
        QTest.keyClick(self.window, Qt.Key.Key_F1)
        self.assertIsNotNone(self.window.help_dialog)
        self.assertTrue(self.window.help_dialog.isVisible())
