import unittest

from chord_editor.domain.document import Directive, LyricLine
from chord_editor.domain.sections import detect_heading, insert_section, section_blocks
from chord_editor.services import chordpro
from chord_editor.services.text_import import analyze_lyrics


class SectionTests(unittest.TestCase):
    def test_repeated_sections_and_title_are_detected(self):
        song = analyze_lyrics("A SONG TITLE\nVERSE 1\nSing together\nCHORUS\nSing again\nVERSE 2\nA new line\nCHORUS\nSing again\nVERSE 3\nOne more verse\nCHORUS\nSing again", "input")
        self.assertEqual(song.lines[0], Directive("{title: A SONG TITLE}"))
        blocks = section_blocks(song)
        self.assertEqual([block.name for block in blocks], ["Verse 1", "Chorus", "Verse 2", "Chorus", "Verse 3", "Chorus"])
        self.assertEqual(len(blocks[0].rows), 1)
        self.assertEqual(chordpro.loads(chordpro.dumps(song)), song)

    def test_only_whole_line_headings_are_detected(self):
        for text in ("Verse 1", "CHORUS", "[Bridge]", "Tag:", "Pre chorus 2"):
            with self.subTest(text=text):
                self.assertIsNotNone(detect_heading(text))
        for text in ("Sing the chorus again", "The verse is sung", "JESUS SAVES JESUS SAVES", "Chorus of voices"):
            with self.subTest(text=text):
                self.assertIsNone(detect_heading(text))

    def test_no_heading_keeps_first_line_as_lyrics(self):
        song = analyze_lyrics("Sing together\nA second line", "filename")
        self.assertEqual(song.lines[0], Directive("{title: filename}"))
        self.assertEqual(song.lines[1], LyricLine("Sing together"))

    def test_explicit_section_end_is_preserved_and_insert_stays_inside(self):
        source = '{title: Example}\n{start_of_verse: label="Verse 1"}\n[G]Sing\n{end_of_verse}\n{soc}\n[C]Again\n{eoc}'
        song = chordpro.loads(source)
        blocks = section_blocks(song)
        self.assertEqual([block.name for block in blocks], ["Verse 1", "Chorus"])
        song.lines.insert(blocks[0].insert_index, LyricLine("New lyric"))
        self.assertIn("New lyric\n{end_of_verse}", chordpro.dumps(song))

    def test_insert_sections_at_each_boundary_preserves_existing_records(self):
        original = "{title: Test}\n{key: G}\n{start_of_verse: Verse}\n[G]First\n{end_of_verse}\n{comment: Chorus}\n[C]Again"
        for index in (2, 5, 7):
            with self.subTest(index=index):
                song = chordpro.loads(original)
                before = list(song.lines)
                insert_section(song, index, "Bridge")
                self.assertEqual(song.lines[:index] + song.lines[index + 2:], before)
                self.assertEqual(song.lines[index:index + 2], [Directive("{comment: Bridge}"), LyricLine()])
                self.assertEqual(chordpro.loads(chordpro.dumps(song)), song)

    def test_insert_before_unheaded_lyrics_keeps_them_in_their_own_section(self):
        song = chordpro.loads("{title: Test}\n[G]First\n[D]Second")
        first, second = song.lines[1:]
        insert_section(song, 1)
        blocks = section_blocks(song)
        self.assertEqual([block.name for block in blocks], ["New section", "Lyrics"])
        self.assertEqual([line for _, line in blocks[1].rows], [first, second])
        self.assertEqual(len(blocks[0].rows), 1)

    def test_insert_section_rejects_midsection_positions_and_invalid_names(self):
        original = "{comment: Verse}\nFirst\nSecond"
        for index, name in ((2, "Bridge"), (-1, "Bridge"), (0, ""), (0, "Bad}name")):
            with self.subTest(index=index, name=name):
                song = chordpro.loads(original)
                with self.assertRaises(ValueError):
                    insert_section(song, index, name)
                self.assertEqual(chordpro.dumps(song), original)
