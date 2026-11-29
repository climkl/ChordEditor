import unittest

from chord_editor.domain.enharmonic import enharmonic_target, respell_song
from chord_editor.domain.metadata import song_key
from chord_editor.services import chordpro


class EnharmonicTests(unittest.TestCase):
    def test_f_sharp_and_g_flat_toggle_with_correct_scale_letters(self):
        source = "{key: F#}\n[F#/A#]Sing [C#/E#]with [B]joy"
        song = chordpro.loads(source)
        self.assertTrue(enharmonic_target(song))
        respell_song(song, True)
        self.assertEqual(chordpro.dumps(song), "{key: Gb}\n[Gb/Bb]Sing [Db/F]with [Cb]joy")
        self.assertFalse(enharmonic_target(song))
        respell_song(song, False)
        self.assertEqual(chordpro.dumps(song), source)

    def test_minor_spelling_preserves_quality_lyrics_and_anchors(self):
        song = chordpro.loads("{key: D#m}\n[D#m7/A#]Glo[A#/C##]ria")
        offsets = [chord.offset for chord in song.lines[1].chords]
        respell_song(song, True)
        self.assertEqual(song_key(song), "Ebm")
        self.assertEqual(chordpro.dumps(song), "{key: Ebm}\n[Ebm7/Bb]Glo[Bb/D]ria")
        self.assertEqual([chord.offset for chord in song.lines[1].chords], offsets)

    def test_natural_key_can_switch_accidental_chords_without_pitch_change(self):
        song = chordpro.loads("{key: F}\n[Bb]Sing [N.C.]again")
        self.assertFalse(enharmonic_target(song))
        respell_song(song, False)
        self.assertEqual(chordpro.dumps(song), "{key: F}\n[A#]Sing [N.C.]again")
        self.assertTrue(enharmonic_target(song))

    def test_no_alternate_spelling_is_a_noop(self):
        song = chordpro.loads("{key: C}\n[C]Sing [G]again")
        self.assertIsNone(enharmonic_target(song))
