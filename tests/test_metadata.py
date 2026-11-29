import unittest

from chord_editor.domain.metadata import normalize_key, set_song_key, song_key
from chord_editor.domain.transposition import transpose_song
from chord_editor.services import chordpro


class KeyTests(unittest.TestCase):
    def test_key_names_are_normalized(self):
        for value, expected in (("bb", "Bb"), ("F♯ minor", "F#m"), ("c major", "C"), ("Am", "Am"), ("", "")):
            with self.subTest(value=value):
                self.assertEqual(normalize_key(value), expected)
        with self.assertRaises(ValueError):
            normalize_key("H")

    def test_set_update_clear_and_round_trip_preserve_lyrics(self):
        song = chordpro.loads("{title: Test}\n{comment: Verse}\n[C]Sing")
        set_song_key(song, "D minor")
        self.assertEqual(song_key(song), "Dm")
        self.assertEqual(chordpro.loads(chordpro.dumps(song)), song)
        set_song_key(song, "Bb")
        self.assertEqual(chordpro.dumps(song).count("{key:"), 1)
        self.assertIn("[C]Sing", chordpro.dumps(song))
        set_song_key(song, "")
        self.assertEqual(song_key(song), "")
        self.assertNotIn("{key:", chordpro.dumps(song))

    def test_transposition_updates_minor_key_and_chords(self):
        song = chordpro.loads("{key: F#m}\n[F#m/C#]Sing")
        transpose_song(song, 2)
        self.assertEqual(song_key(song), "G#m")
        self.assertIn("[G#m/D#]", chordpro.dumps(song))

    def test_no_key_is_invented_when_transposing(self):
        song = chordpro.loads("[C]Sing")
        transpose_song(song, 2)
        self.assertEqual(song_key(song), "")
