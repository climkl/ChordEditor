import unittest

from chord_editor.domain.document import Chord, LyricLine
from chord_editor.domain.transposition import transpose_chord


class AnchorTests(unittest.TestCase):
    def test_insert_before_anchor_follows_original_lyric(self):
        line = LyricLine("Sing joy", [Chord(5, "D")])
        line.replace_text("Sing with joy")
        self.assertEqual(line.chords[0].offset, 10)

    def test_deleted_anchors_collapse_in_order_at_boundary(self):
        line = LyricLine("Sing Gloria now", [Chord(5, "G"), Chord(8, "D"), Chord(11, "C")])
        line.replace_text("Sing  now")
        self.assertEqual([(c.offset, c.symbol) for c in line.chords], [(5, "G"), (5, "D"), (5, "C")])

    def test_multiple_chords_inside_one_word(self):
        line = LyricLine("Gloriaaaa", [Chord(0, "G"), Chord(3, "D"), Chord(6, "C")])
        line.replace_text("Oh Gloriaaaa")
        self.assertEqual([c.offset for c in line.chords], [3, 6, 9])

    def test_chord_only_line_accepts_new_lyrics(self):
        line = LyricLine("", [Chord(0, "D")])
        line.replace_text("Sing")
        self.assertEqual(line.chords[0].offset, 4)

    def test_transposition_preserves_quality_and_transposes_bass(self):
        self.assertEqual(transpose_chord("Cm7/G", 2), "Dm7/A")
        self.assertEqual(transpose_chord("D/F#", -2, flats=True), "C/E")
        self.assertEqual(transpose_chord("C6/9", 2), "D6/9")
        self.assertEqual(transpose_chord("N.C.", 3), "N.C.")


if __name__ == "__main__":
    unittest.main()
