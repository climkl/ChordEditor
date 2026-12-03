"""Preview settings and real PDF output share the same paginated layout."""

import os
from dataclasses import asdict
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import pdfplumber

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QFont, QFontDatabase, QTextLayout
from PySide6.QtCore import QSize
from PySide6.QtPdf import QPdfDocument
from PySide6.QtWidgets import QApplication, QFileDialog, QLabel, QLineEdit
from shiboken6 import delete

from chord_editor.services import chordpro
from chord_editor.domain.preferences import set_preference
from chord_editor.ui.export_preview import ExportPreview
from chord_editor.ui.fonts import FONT_CHOICES
from chord_editor.ui.print_layout import ExportOptions, PrintLayout
from chord_editor.ui.song_sheet import SongSheet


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

    def test_chord_only_to_lyric_spacing_scales_and_follows_wrapping(self):
        for scale in (60, 100, 180):
            for lyrics in ("Sing together", "[C]Sing to[G]gether"):
                with self.subTest(scale=scale, lyrics=lyrics):
                    song = chordpro.loads("{comment: Ending}\n" + "[F#m7/C#]" * 40 + "\n" + lyrics)
                    original = chordpro.dumps(song)
                    layout = PrintLayout(song, ExportOptions(columns=2, scale=scale))
                    rows = [row for page in layout.pages for _, _, row in page if row.kind == "lyric"]
                    instrumental = [row for row in rows if not row.text]
                    self.assertGreater(len(instrumental), 1)
                    normal_height = layout.line_height("chord") + 2
                    self.assertTrue(all(row.height == normal_height for row in instrumental[:-1]))
                    self.assertAlmostEqual(instrumental[-1].height, normal_height + 12 * scale / 100)
                    self.assertEqual(chordpro.dumps(song), original)
                    plain = PrintLayout(song, ExportOptions(include_chords=False, scale=scale))
                    self.assertTrue(all(row.text for page in plain.pages for _, _, row in page
                                        if row.kind == "lyric"))

    def test_chord_only_spacing_requires_direct_lyrics_in_same_section(self):
        for following in ("", "\nSing", "[G]\nSing", "{ci: Softly}\nSing",
                          "{comment: Verse}\nSing", "{end_of_verse}\nSing"):
            with self.subTest(following=following):
                layout = PrintLayout(chordpro.loads("{comment: Intro}\n[C]\n" + following), ExportOptions())
                first = next(row for page in layout.pages for _, _, row in page if row.chords)
                self.assertEqual(first.height, layout.line_height("chord") + 2)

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

    def test_pdf_preserves_fractional_letter_spacing_and_chord_anchors(self):
        self.check_pdf_spacing_and_anchors("System default")

    def test_bundled_pdf_font_preserves_family_spacing_and_chord_anchors(self):
        self.check_pdf_spacing_and_anchors("Lato")

    def check_pdf_spacing_and_anchors(self, family):
        song = chordpro.loads("[C]He [G]who was before")
        set_preference(song, "font", family)
        layout = PrintLayout(song, ExportOptions())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "spacing.pdf"
            layout.export_pdf(path)
            with pdfplumber.open(path) as document:
                page = document.pages[0].dedupe_chars()
                self.assertFalse(page.images)
                lyric = [char for char in page.chars if abs(char["size"] - 11) < 0.01]
                self.assertEqual(" ".join("".join(char["text"] for char in lyric).split()), "He who was before")
                advance = lyric[1]["x0"] - lyric[0]["x0"]
                shaped = QTextLayout("He who was before", layout.fonts["lyric"])
                shaped.beginLayout()
                text_line = shaped.createLine()
                shaped.endLayout()
                # Include pair kerning, which differs between font families.
                self.assertAlmostEqual(advance, text_line.cursorToX(1)[0] - text_line.cursorToX(0)[0], delta=0.02)
                # A system UI font can have a different embedded PostScript name
                # (notably on macOS). A bundled face has a stable PDF identity.
                if family != "System default":
                    family_name = family.replace(" ", "").replace("-", "").lower()
                    self.assertTrue(all(family_name in char["fontname"].replace("-", "").lower() for char in lyric))
                chords = [char for char in page.chars if abs(char["size"] - 10) < 0.01 and char["text"] in ("C", "G")]
                self.assertEqual([char["text"] for char in chords], ["C", "G"])
                # Synthetic bold can paint half a point either side of its origin.
                self.assertAlmostEqual(chords[0]["x0"], lyric[0]["x0"], delta=0.6)
                self.assertAlmostEqual(chords[1]["x0"] - chords[0]["x0"],
                                       lyric[3]["x0"] - lyric[0]["x0"], delta=0.02)

    def test_pdf_uses_editor_family_and_regular_lyric_weight_for_every_font_choice(self):
        for family in FONT_CHOICES:
            with self.subTest(family=family):
                song = chordpro.loads("{title: Font test}\n{c: Verse}\n[C]Sing")
                set_preference(song, "font", family)
                sheet = SongSheet(song)
                try:
                    sheet.ensurePolished()
                    editor = sheet.findChild(QLineEdit, "lyricText")
                    layout = PrintLayout(song, ExportOptions())
                    self.assertEqual(layout.fonts["lyric"].family(), editor.font().family())
                    self.assertEqual(layout.fonts["lyric"].weight(), editor.font().weight())
                    self.assertTrue(all(font.family() == editor.font().family() for font in layout.fonts.values()))
                    self.assertTrue(layout.fonts["chord"].bold())
                    self.assertTrue(layout.fonts["title"].bold())
                finally:
                    sheet.close()
                    delete(sheet)

    def test_light_weight_refreshes_exports_and_round_trips_without_changing_editor_font(self):
        song = self.song(1)
        original_source = chordpro.dumps(song)
        dialog = ExportPreview(song)
        self.addCleanup(dialog.close)
        self.assertEqual(dialog.options().text_weight, "regular")
        dialog.text_weight.setCurrentIndex(dialog.text_weight.findData("light"))
        self.assertTrue(dialog.options_modified)
        self.assertTrue(dialog.refresh_timer.isActive())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "light.pdf"
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "")):
                dialog.export_pdf()
            self.assertEqual(path.read_bytes(), dialog.layout_preview.pdf_data())
        self.assertEqual(dialog.layout_preview.fonts["lyric"].weight(), QFont.Weight.Light)
        self.assertTrue(dialog.layout_preview.fonts["chord"].bold())
        self.assertTrue(dialog.layout_preview.fonts["title"].bold())
        self.assertEqual(chordpro.dumps(song), original_source)
        set_preference(song, "export", asdict(dialog.options()))
        restored = chordpro.loads(chordpro.dumps(song))
        self.assertEqual(ExportOptions.for_song(restored).text_weight, "light")
        restored_dialog = ExportPreview(restored)
        self.addCleanup(restored_dialog.close)
        self.assertEqual(restored_dialog.text_weight.currentData(), "light")
        set_preference(restored, "export", {"text_weight": "unsupported"})
        self.assertEqual(ExportOptions.for_song(restored).text_weight, "regular")

    def test_pdf_groups_chords_with_their_lyrics_and_leaves_space_between_pairs(self):
        layout = PrintLayout(chordpro.loads("[C]First phrase\n[G]Second phrase"), ExportOptions())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "vertical-spacing.pdf"
            layout.export_pdf(path)
            with pdfplumber.open(path) as document:
                words = document.pages[0].dedupe_chars().extract_words()
                first = next(word for word in words if word["text"] == "First")
                second = next(word for word in words if word["text"] == "Second")
                chord = next(word for word in words if word["text"] == "G")
                chord_to_lyric = second["top"] - chord["bottom"]
                between_pairs = chord["top"] - first["bottom"]
                self.assertGreater(chord_to_lyric, 0)
                self.assertGreater(between_pairs, chord_to_lyric)

    def test_compact_pdf_header_precedes_both_columns_and_uses_smaller_title(self):
        song = self.song(6)
        song.description = "Original composer credits\nTempo: 80"
        layout = PrintLayout(song, ExportOptions(columns=2))
        self.assertEqual(layout.header_description_lines, song.description.split("\n"))
        first_page = layout.pages[0]
        left_top = min(y for x, y, _ in first_page if x < layout.width / 2)
        right_top = min(y for x, y, _ in first_page if x > layout.width / 2)
        self.assertEqual(left_top, right_top)
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "compact.pdf"
            layout.export_pdf(path)
            with pdfplumber.open(path) as document:
                page = document.pages[0].dedupe_chars()
                title = [char for char in page.chars if abs(char["size"] - 18) < 0.01]
                self.assertEqual(" ".join("".join(char["text"] for char in title).split()), "Export test")
                text = page.extract_text()
                self.assertEqual(text.count("Original composer credits"), 1)
                self.assertEqual(text.count("Tempo: 80"), 1)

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

    def test_preview_pixels_match_the_saved_pdf_at_multiple_zoom_levels(self):
        song = chordpro.loads("{title: PDF preview}\n{comment: Verse}\n[Cmaj7]He [F2]sings\n{ci: Softly}\n| [G(4)] | [C] |")
        song.description = "Composer credits"
        song.footer = "Original test footer"
        for orientation in ("portrait", "landscape"):
            with self.subTest(orientation=orientation), tempfile.TemporaryDirectory() as folder:
                layout = PrintLayout(song, ExportOptions(columns=2, scale=125, orientation=orientation))
                previews = [layout.page_image(0, width) for width in (600, 1200)]
                path = Path(folder) / "same-as-preview.pdf"
                with patch.object(layout, "_render_pdf", side_effect=AssertionError("PDF must not be regenerated")):
                    layout.export_pdf(path)
                self.assertEqual(path.read_bytes(), layout.pdf_data())
                document = QPdfDocument(self.app)
                try:
                    document.load(str(path))
                    for preview in previews:
                        saved_image = document.render(0, QSize(preview.width(), preview.height()))
                        self.assertEqual(preview, saved_image)
                finally:
                    document.close()
                    delete(document)

    def test_export_dialog_saves_the_already_previewed_document(self):
        dialog = ExportPreview(self.song(1))
        self.addCleanup(dialog.close)
        previewed_layout = dialog.layout_preview
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "previewed.pdf"
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "")), \
                    patch.object(PrintLayout, "_render_pdf", side_effect=AssertionError("Preview must be reused")):
                dialog.export_pdf()
            self.assertIs(dialog.layout_preview, previewed_layout)
            self.assertEqual(path.read_bytes(), previewed_layout.pdf_data())

    def test_font_change_is_applied_when_exporting_before_preview_timer_fires(self):
        song = chordpro.loads("[C]Sing")
        set_preference(song, "font", "Inter")
        dialog = ExportPreview(song)
        self.addCleanup(dialog.close)
        self.assertEqual(dialog.font_selector.currentText(), "Inter")
        self.assertFalse(dialog.options_modified)
        dialog.font_selector.setCurrentText("Lato")
        self.assertTrue(dialog.options_modified)
        self.assertTrue(dialog.refresh_timer.isActive())
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "font.pdf"
            with patch.object(QFileDialog, "getSaveFileName", return_value=(str(path), "")):
                dialog.export_pdf()
            self.assertEqual(dialog.layout_preview.fonts["lyric"].family(), "Lato")
            with pdfplumber.open(path) as document:
                self.assertTrue(document.pages[0].chars)
                self.assertTrue(all("Lato" in char["fontname"] for char in document.pages[0].chars))
