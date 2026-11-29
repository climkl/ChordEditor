import unittest

from chord_editor.domain.reordering import move_chord, move_lines, move_section
from chord_editor.domain.document import Chord, LyricLine
from chord_editor.services import chordpro


class ReorderingTests(unittest.TestCase):
    def test_chord_move_preserves_identity_when_duplicate_symbols_exist(self):
        first, second = Chord(0, "G"), Chord(0, "G")
        source = LyricLine("Sing", [first, second])
        target = LyricLine("Gloriaaaa")
        self.assertTrue(move_chord(source, target, second, 3))
        self.assertIs(source.chords[0], first)
        self.assertIs(target.chords[0], second)
        self.assertEqual(second.offset, 3)
        self.assertEqual(second.symbol, "G")

    def test_selected_lines_move_across_sections_with_chords_and_order(self):
        song = chordpro.loads("{comment: Verse 1}\n[G]First\n[D]Second\nThird\n{comment: Chorus}\n[C]Again")
        first, second = song.lines[1:3]
        self.assertTrue(move_lines(song, [2, 1], 6))
        self.assertEqual(chordpro.dumps(song), "{comment: Verse 1}\nThird\n{comment: Chorus}\n[C]Again\n[G]First\n[D]Second")
        self.assertIs(song.lines[-2], first)
        self.assertIs(song.lines[-1], second)

    def test_noncontiguous_selection_keeps_original_order(self):
        song = chordpro.loads("A\nB\nC\nD")
        self.assertTrue(move_lines(song, [3, 1], 0))
        self.assertEqual(chordpro.dumps(song), "B\nD\nA\nC")

    def test_section_move_keeps_explicit_end_and_chord_anchors(self):
        song = chordpro.loads("{title: Example}\n{start_of_verse: Verse 1}\n[G]Glo[D]ria\n{end_of_verse}\n{soc}\n[C]Again\n{eoc}")
        self.assertTrue(move_section(song, 4, 1))
        self.assertEqual(chordpro.dumps(song), "{title: Example}\n{soc}\n[C]Again\n{eoc}\n{start_of_verse: Verse 1}\n[G]Glo[D]ria\n{end_of_verse}")

    def test_move_to_same_place_is_noop_and_invalid_line_indices_rejected(self):
        song = chordpro.loads("{comment: Verse}\nFirst\nSecond")
        before = chordpro.dumps(song)
        self.assertFalse(move_section(song, 0, 3))
        self.assertFalse(move_lines(song, [1], 1))
        self.assertFalse(move_lines(song, [0], 2))
        self.assertEqual(chordpro.dumps(song), before)
