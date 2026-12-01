"""Preview settings and real PDF output share the same paginated layout."""

import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import QApplication, QFileDialog, QLabel
from shiboken6 import delete

from chord_editor.services import chordpro
from chord_editor.ui.export_preview import ExportPreview
from chord_editor.ui.print_layout import ExportOptions, PrintLayout


class ExportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        font_path = Path("C:/Windows/Fonts/segoeui.ttf")
        if font_path.exists():
            QFontDatabase.addApplicationFont(str(font_path))
            cls.app.setFont(QFont("Segoe UI", 10))

    def song(self, verses=6):
        sections = ["{title: Export test}", "{key: G}"]
        for index in range(verses):
            sections.append(f"{{comment: Verse {index + 1}}}")
            sections.extend([f"[G]Sing together [D]line {number + 1}" for number in range(8)])
        return chordpro.loads("\n".join(sections))

    def test_columns_scale_and_chords_change_layout(self):
        song = self.song()
        single = PrintLayout(song, ExportOptions())
        double = PrintLayout(song, ExportOptions(columns=2))
        self.assertLessEqual(len(double.pages), len(single.pages))
        self.assertTrue(any(x > double.width / 2 for page in double.pages for x, _, _ in page))
        large = PrintLayout(song, ExportOptions(scale=150))
        self.assertGreaterEqual(len(large.pages), len(single.pages))
        plain = PrintLayout(song, ExportOptions(include_chords=False))
        self.assertFalse(any(row.chords for page in plain.pages for _, _, row in page))
        self.assertTrue(any(row.chords for page in single.pages for _, _, row in page))

    def test_long_lyric_and_chord_wrap_preserve_all_content(self):
        text = "Sing together with a joyful melody " * 4
        source = text[:-4] + "[F#m7/C#]" + text[-4:]
        song = chordpro.loads(source)
        layout = PrintLayout(song, ExportOptions(columns=2, scale=150))
        rows = [row for page in layout.pages for _, _, row in page if row.kind == "lyric"]
        self.assertEqual("".join(row.text for row in rows), text)
        self.assertEqual([symbol for row in rows for _, symbol in row.chords], ["F#m7/C#"])
        for row in rows:
            for x, symbol in row.chords:
                self.assertLessEqual(x + layout.metrics["chord"].horizontalAdvance(symbol), layout.column_width + 0.1)

    def test_include_key_controls_preview_and_pdf_without_changing_song(self):
        song = self.song(1)
        original_source = chordpro.dumps(song)
        dialog = ExportPreview(song)
        self.addCleanup(dialog.close)
        self.assertTrue(dialog.include_key.isChecked())
        self.assertEqual(dialog.layout_preview.key, "G")
        original_top = dialog.layout_preview.body_top
        with tempfile.TemporaryDirectory() as folder:
            for include_key in (False, True):
                dialog.include_key.setChecked(include_key)
                self.assertTrue(dialog.options_modified)
                self.assertTrue(dialog.refresh_timer.isActive())
                path = Path(folder) / "key.pdf"
                with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "")):
                    dialog.export_pdf()
                layout = dialog.layout_preview
                self.assertEqual(layout.key, "G" if include_key else "")
                self.assertEqual(layout.body_top, original_top if include_key else original_top - 10)
                document = QPdfDocument(self.app)
                try:
                    document.load(str(path))
                    text = "".join(document.getAllText(0).text().split())
                    self.assertEqual("Key:G" in text, include_key)
                    self.assertIn("Singtogether", text)
                finally:
                    document.close()
                    delete(document)
        self.assertEqual(chordpro.dumps(song), original_source)

    def test_real_pdf_can_be_read_and_has_expected_pages_and_text(self):
        layout = PrintLayout(self.song(), ExportOptions(columns=2))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "export.pdf"
            layout.export_pdf(path)
            self.assertTrue(path.read_bytes().startswith(b"%PDF"))
            document = QPdfDocument(self.app)
            try:
                document.load(str(path))
                self.assertEqual(document.pageCount(), len(layout.pages))
                text = "".join("".join(document.getAllText(index).text().split()) for index in range(document.pageCount()))
                self.assertIn("Exporttest", text)
                self.assertIn("Verse6", text)
                self.assertIn("Singtogether", text)
            finally:
                document.close()
                delete(document)

    def test_final_export_uses_latest_settings_and_cancel_does_not_write(self):
        dialog = ExportPreview(self.song(1))
        dialog.columns.buttons[2].click()
        dialog.orientation.buttons["landscape"].click()
        dialog.scale.setValue(125)
        dialog.include_chords.setChecked(False)
        with patch.object(QFileDialog, "getSaveFileName", return_value=("", "")):
            dialog.export_pdf()
        self.assertEqual(dialog.layout_preview.options, ExportOptions(2, 125, False, "landscape"))
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "final.pdf"
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "")):
                dialog.export_pdf()
            self.assertTrue(path.exists())
            self.assertIn("PDF exported", dialog.toast.text())
        dialog.close()

    def test_landscape_pdf_and_preview_have_the_same_orientation(self):
        layout = PrintLayout(self.song(2), ExportOptions(columns=2, orientation="landscape"))
        image = layout.page_image(0)
        self.assertGreater(image.width(), image.height())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "landscape.pdf"
            layout.export_pdf(path)
            document = QPdfDocument(self.app)
            try:
                document.load(str(path))
                size = document.pagePointSize(0)
                self.assertGreater(size.width(), size.height())
                self.assertAlmostEqual(size.width(), layout.width, delta=1)
                self.assertAlmostEqual(size.height(), layout.height, delta=1)
            finally:
                document.close()
                delete(document)

    def test_preview_scale_changes_images_without_changing_export(self):
        dialog = ExportPreview(self.song(1))
        self.addCleanup(dialog.close)
        original_layout = dialog.layout_preview
        original_options = dialog.options()
        original_count = dialog.page_count.text()
        for scale in (150, 250, 50):
            dialog.preview_scale.setValue(scale)
            labels = dialog.preview.widget().findChildren(QLabel)
            self.assertEqual(labels[0].pixmap().width(), round(600 * scale / 100))
            self.assertIs(dialog.layout_preview, original_layout)
            self.assertEqual(dialog.options(), original_options)
            self.assertEqual(dialog.page_count.text(), original_count)
            self.assertFalse(dialog.options_modified)
            self.assertFalse(dialog.refresh_timer.isActive())
        with patch.object(QFileDialog, "getSaveFileName", return_value=("preview-scale.pdf", "")), \
                patch.object(PrintLayout, "export_pdf", autospec=True) as export:
            dialog.export_pdf()
        exported_layout = export.call_args.args[0]
        self.assertEqual(exported_layout.options, original_options)
        self.assertEqual(exported_layout.pages, original_layout.pages)
