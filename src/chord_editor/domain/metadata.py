"""Editable song metadata represented as standard ChordPro directives."""

import re

from chord_editor.domain.document import Directive, Song
from chord_editor.domain.sections import directive_parts


def normalize_key(value: str) -> str:
    value = value.strip().replace("♯", "#").replace("♭", "b")
    if not value:
        return ""
    match = re.fullmatch(r"([A-Ga-g])([#b]?)(?:\s*(m|min|minor|maj|major))?", value, re.I)
    if not match:
        raise ValueError("Enter a key such as C, F#, Bb, Am, or F# minor.")
    root, accidental, quality = match.groups()
    accidental = accidental.lower()
    return root.upper() + accidental + ("m" if quality and quality.lower() in ("m", "min", "minor") else "")


def song_key(song: Song) -> str:
    for line in song.lines:
        parts = directive_parts(line.source) if isinstance(line, Directive) else None
        if parts and parts[0] == "key":
            return parts[1]
    return ""


def set_song_key(song: Song, value: str) -> None:
    value = normalize_key(value)
    for index, line in enumerate(song.lines):
        parts = directive_parts(line.source) if isinstance(line, Directive) else None
        if parts and parts[0] == "key":
            if value:
                line.source = f"{{key: {value}}}"
            else:
                song.lines.pop(index)
            return
    if value:
        index = 0
        if song.lines and isinstance(song.lines[0], Directive):
            parts = directive_parts(song.lines[0].source)
            if parts and parts[0] in ("title", "t"):
                index = 1
        song.lines.insert(index, Directive(f"{{key: {value}}}"))
