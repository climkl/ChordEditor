from pathlib import Path
import tempfile
import unittest

from chord_editor.domain.document import Chord, LyricLine, Song
from chord_editor.services import chordpro, song_files


class ChordProTests(unittest.TestCase):
    def test_round_trip_preserves_adjacent_anchors_directives_and_blank_lines(self):
        source = "{title: Test}\n{unknown: preserve me}\n[G]Glo[D]ri[Em][C]aaa\n\n[D][G]\n"
        self.assertEqual(chordpro.dumps(chordpro.loads(source)), source)

    def test_literal_markup_characters_round_trip(self):
        song = Song([LyricLine("# Sing [loud] {twice} \\", [Chord(7, "G")])])
        self.assertEqual(chordpro.loads(chordpro.dumps(song)), song)

    def test_invalid_source_reports_line(self):
        for source in ("Lyrics\n[C", "Lyrics\n[]", "Lyrics\nC]", "Lyrics\n{title: X"):
            with self.subTest(source=source), self.assertRaisesRegex(chordpro.SourceError, "Line 2"):
                chordpro.loads(source)

    def test_utf8_save_and_load(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "song.cho"
            source = "{title: A song}\n[D♭]唱歌\n"
            song_files.write_song(path, source)
            self.assertEqual(song_files.read_song(path), source)
            song_files.write_song(path, "Replacement")
            self.assertEqual(song_files.read_song(path), "Replacement")
            self.assertEqual(list(Path(folder).iterdir()), [path])
