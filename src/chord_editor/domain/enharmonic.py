"""Change sharp/flat spelling while preserving every note's pitch."""

from chord_editor.domain.document import Directive, LyricLine, Song
from chord_editor.domain.metadata import normalize_key, song_key
from chord_editor.domain.sections import directive_parts
from chord_editor.domain.transposition import NOTE, destination_spelling, transpose_chord, transpose_note_prefix


def normalized_song_key(song):
    try:
        return normalize_key(song_key(song))
    except ValueError:
        return ""


def enharmonic_target(song: Song) -> bool | None:
    """True means switch to flats, False to sharps, None means no alternative."""
    key = normalized_song_key(song)
    match = NOTE.fullmatch(key)
    if match and match[2]:
        return "#" in match[2]
    sharps = flats = 0
    for line in song.lines:
        if isinstance(line, LyricLine):
            for chord in line.chords:
                for part in chord.symbol.split("/", 1):
                    note = NOTE.fullmatch(part)
                    if note:
                        sharps += note[2].count("#") + note[2].count("♯")
                        flats += note[2].count("b") + note[2].count("♭")
        elif isinstance(line, Directive):
            parts = directive_parts(line.source)
            if parts and parts[0] == "key":
                note = NOTE.fullmatch(parts[1])
                if note:
                    sharps += note[2].count("#") + note[2].count("♯")
                    flats += note[2].count("b") + note[2].count("♭")
    return sharps >= flats if sharps or flats else None


def alternate_key(song: Song, flats: bool) -> str:
    return transpose_note_prefix(normalized_song_key(song), 0, flats)


def respell_song(song: Song, flats: bool) -> None:
    key = alternate_key(song, flats)
    context = destination_spelling(key, 0) if "#" in key or "b" in key else None
    for line in song.lines:
        if isinstance(line, LyricLine):
            for chord in line.chords:
                chord.symbol = transpose_chord(chord.symbol, 0, flats,
                                               spellings=context[2] if context else None)
        elif isinstance(line, Directive):
            parts = directive_parts(line.source)
            if parts and parts[0] == "key":
                try:
                    original = normalize_key(parts[1])
                except ValueError:
                    context = None
                    continue
                if original:
                    key = transpose_note_prefix(original, 0, flats)
                    context = destination_spelling(key, 0) if "#" in key or "b" in key else None
                    line.source = f"{{key: {key}}}"
