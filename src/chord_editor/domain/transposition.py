"""Transpose chord roots and slash bass notes without changing chord quality."""

import re

from chord_editor.domain.document import Directive, LyricLine, Song
from chord_editor.domain.metadata import normalize_key, song_key
from chord_editor.domain.sections import directive_parts

SHARPS = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
FLATS = ("C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B")
NATURALS = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
NOTE = re.compile(r"^([A-G])([#b♯♭]{0,2})(.*)$")
MAJOR_KEYS = ("C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B")
MINOR_KEYS = ("Cm", "C#m", "Dm", "Ebm", "Em", "Fm", "F#m", "Gm", "G#m", "Am", "Bbm", "Bm")


def note_pitch(root: str, accidental: str) -> int:
    shift = sum({"#": 1, "♯": 1, "b": -1, "♭": -1}.get(char, 0) for char in accidental)
    return (NATURALS[root] + shift) % 12


def destination_spelling(value: str, semitones: int):
    """Choose a practical tonic and spell its seven scale notes by letter."""
    try:
        key = normalize_key(value)
    except ValueError:
        return None
    if not key:
        return None
    match = NOTE.fullmatch(key)
    root, accidental, _ = match.groups()
    pitch = (note_pitch(root, accidental) + semitones) % 12
    minor = key.endswith("m")
    tonic = (MINOR_KEYS if minor else MAJOR_KEYS)[pitch] if semitones % 12 else key
    # F/Dm have flat signatures despite having a natural tonic.
    flats = "b" in tonic or tonic in ("F", "Dm", "Gm", "Cm", "Fm")
    letters = "CDEFGAB"
    start = letters.index(tonic[0])
    intervals = (0, 2, 3, 5, 7, 8, 10) if minor else (0, 2, 4, 5, 7, 9, 11)
    spellings = {}
    for degree, interval in enumerate(intervals):
        letter = letters[(start + degree) % 7]
        scale_pitch = (pitch + interval) % 12
        difference = (scale_pitch - NATURALS[letter] + 6) % 12 - 6
        suffix = "#" * difference if difference > 0 else "b" * -difference
        spellings[scale_pitch] = letter + suffix
    if minor:
        # Minor-key dominant chords also use the raised seventh (e.g. D/F# in Gm).
        letter = letters[(start + 6) % 7]
        leading_pitch = (pitch + 11) % 12
        difference = (leading_pitch - NATURALS[letter] + 6) % 12 - 6
        suffix = "#" * difference if difference > 0 else "b" * -difference
        spellings[leading_pitch] = letter + suffix
    return tonic, flats, spellings


def transpose_note_prefix(value: str, semitones: int, flats: bool, spellings=None) -> str:
    match = NOTE.fullmatch(value)
    if not match:
        return value
    root, accidental, suffix = match.groups()
    names = FLATS if flats else SHARPS
    pitch = (note_pitch(root, accidental) + semitones) % 12
    return (spellings or {}).get(pitch, names[pitch]) + suffix


def transpose_chord(symbol: str, semitones: int, flats: bool = False, *, spellings=None) -> str:
    # Preserve annotations such as N.C. and slash suffixes such as C6/9.
    root, slash, bass = symbol.partition("/")
    result = transpose_note_prefix(root, semitones, flats, spellings)
    if slash:
        result += "/" + transpose_note_prefix(bass, semitones, flats, spellings)
    return result


def transpose_song(song: Song, semitones: int, flats: bool | None = None) -> None:
    context = destination_spelling(song_key(song), semitones)
    for line in song.lines:
        if isinstance(line, LyricLine):
            use_flats = flats if flats is not None else context[1] if context else semitones < 0
            spellings = context[2] if context and flats is None else None
            for chord in line.chords:
                chord.symbol = transpose_chord(chord.symbol, semitones, use_flats, spellings=spellings)
        elif isinstance(line, Directive):
            parts = directive_parts(line.source)
            if parts and parts[0] == "key":
                context = destination_spelling(parts[1], semitones)
                if context:
                    key = context[0] if flats is None else transpose_note_prefix(normalize_key(parts[1]), semitones, flats)
                    line.source = f"{{key: {key}}}"
