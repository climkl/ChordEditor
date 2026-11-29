from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from chord_editor.domain.document import LyricLine
from chord_editor.services import chordpro, text_import


class TextImportTests(unittest.TestCase):
    def test_text_is_literal_and_blank_lines_and_unicode_survive(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "My song.txt"
            path.write_bytes("\ufeffVerse 1\r\nSing [loud]\r\n\r\n唱歌".encode("utf-8"))
            song = text_import.import_document(path)
            self.assertEqual(song.lines[0].source, "{title: My song}")
            self.assertEqual(song.lines[1].source, "{comment: Verse 1}")
            self.assertEqual([line.text for line in song.lines[2:]], ["Sing [loud]", "", "唱歌"])
            self.assertTrue(all(not line.chords for line in song.lines[2:]))
            self.assertEqual(chordpro.loads(chordpro.dumps(song)), song)

    def test_word_paragraphs_runs_breaks_tabs_and_tables(self):
        xml = '''<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
          <w:body>
            <w:p><w:r><w:t>Verse 1</w:t></w:r></w:p>
            <w:p><w:r><w:t>Sing </w:t></w:r><w:r><w:t>together</w:t><w:br/><w:t>Again</w:t><w:tab/><w:t>now</w:t></w:r></w:p>
            <w:p/>
            <w:tbl><w:tr><w:tc><w:p><w:r><w:t>Table lyric</w:t></w:r></w:p></w:tc></w:tr></w:tbl>
          </w:body></w:document>'''
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "Song.docx"
            with ZipFile(path, "w") as archive:
                archive.writestr("word/document.xml", xml)
            song = text_import.import_document(path)
            self.assertEqual([line.text for line in song.lines if isinstance(line, LyricLine)],
                             ["Sing together", "Again\tnow", "", "Table lyric"])

    def test_broken_word_file_has_readable_error(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "broken.docx"
            path.write_text("Not a document", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Word .docx"):
                text_import.import_document(path)

    def test_legacy_doc_is_not_supported(self):
        with self.assertRaisesRegex(ValueError, ".txt or .docx"):
            text_import.import_document(Path("old.doc"))
