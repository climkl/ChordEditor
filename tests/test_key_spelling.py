import unittest

from chord_editor.domain.metadata import song_key
from chord_editor.domain.transposition import transpose_song
from chord_editor.services import chordpro


class KeySpellingTests(unittest.TestCase):
    def test_f_uses_b_flat_when_reached_from_either_direction(self):
        for source, shift in (("{key: E}\n[E]One [A]two [B/D#]three", 1),
                              ("{key: G}\n[G]One [C]two [D/F#]three", -2)):
            with self.subTest(shift=shift):
                song = chordpro.loads(source)
                transpose_song(song, shift)
                self.assertEqual(chordpro.dumps(song), "{key: F}\n[F]One [Bb]two [C/E]three")

    def test_g_uses_f_sharp_when_transposing_down(self):
        song = chordpro.loads("{key: Ab}\n[Ab]One [Db]two [Eb/G]three")
        transpose_song(song, -1)
        self.assertEqual(chordpro.dumps(song), "{key: G}\n[G]One [C]two [D/F#]three")

    def test_minor_key_uses_flat_signature_and_correct_dominant_bass(self):
        song = chordpro.loads("{key: F#m}\n[F#m]One [A]two [C#/E#]three")
        transpose_song(song, 1)
        self.assertEqual(chordpro.dumps(song), "{key: Gm}\n[Gm]One [Bb]two [D/F#]three")

    def test_sharp_key_spells_leading_note_with_correct_letter(self):
        song = chordpro.loads("{key: F}\n[F]One [Bb]two [C/E]three")
        transpose_song(song, 1)
        self.assertEqual(chordpro.dumps(song), "{key: F#}\n[F#]One [B]two [C#/E#]three")

    def test_key_changes_use_their_own_destination_signatures(self):
        song = chordpro.loads("{key: E}\n[A]One\n{key: Gb}\n[Db/F]Two")
        transpose_song(song, 1)
        self.assertEqual(chordpro.dumps(song), "{key: F}\n[Bb]One\n{key: G}\n[D/F#]Two")

    def test_double_accidental_round_trip_preserves_pitch(self):
        song = chordpro.loads("{key: F#m}\n[C#/E#]Sing")
        transpose_song(song, 2)
        self.assertIn("[D#/F##]", chordpro.dumps(song))
        transpose_song(song, -2)
        self.assertEqual(chordpro.dumps(song), "{key: F#m}\n[C#/E#]Sing")

    def test_unset_key_does_not_invent_a_key(self):
        song = chordpro.loads("[A]Sing")
        transpose_song(song, 1)
        self.assertEqual(song_key(song), "")
        self.assertIn("[A#]", chordpro.dumps(song))
