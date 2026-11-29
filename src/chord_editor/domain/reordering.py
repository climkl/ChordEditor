"""Move complete lyric records and section ranges without changing their chords."""

from chord_editor.domain.document import Chord, Directive, LyricLine, Song
from chord_editor.domain.sections import directive_parts, section_name


def move_lines(song: Song, indices: list[int], target: int) -> bool:
    indices = sorted(set(indices))
    if not indices or not 0 <= target <= len(song.lines):
        return False
    if any(index < 0 or index >= len(song.lines) or not isinstance(song.lines[index], LyricLine)
           for index in indices):
        return False
    before = list(song.lines)
    chosen = [song.lines[index] for index in indices]
    selected = set(indices)
    remaining = [line for index, line in enumerate(song.lines) if index not in selected]
    destination = target - sum(index < target for index in indices)
    remaining[destination:destination] = chosen
    song.lines[:] = remaining
    return song.lines != before


def section_range(song: Song, header_index: int) -> tuple[int, int]:
    header = song.lines[header_index]
    if not isinstance(header, Directive) or section_name(header.source) is None:
        raise ValueError("Choose a section header to move.")
    for index in range(header_index + 1, len(song.lines)):
        line = song.lines[index]
        if not isinstance(line, Directive):
            continue
        if section_name(line.source) is not None:
            return header_index, index
        parts = directive_parts(line.source)
        if parts and (parts[0].startswith("end_of_") or parts[0] in ("eoc", "eov", "eob")):
            return header_index, index + 1
    return header_index, len(song.lines)


def move_section(song: Song, header_index: int, target: int) -> bool:
    start, end = section_range(song, header_index)
    if not 0 <= target <= len(song.lines) or start <= target <= end:
        return False
    if target < len(song.lines):
        destination = song.lines[target]
        if not isinstance(destination, Directive) or section_name(destination.source) is None:
            return False
    chunk = song.lines[start:end]
    del song.lines[start:end]
    if target > end:
        target -= end - start
    song.lines[target:target] = chunk
    return True


def remove_section(song: Song, header_index: int) -> None:
    start, end = section_range(song, header_index)
    del song.lines[start:end]


def move_chord(source: LyricLine, target: LyricLine, chord: Chord, offset: int) -> bool:
    if not 0 <= offset <= len(target.text):
        return False
    index = next((index for index, item in enumerate(source.chords) if item is chord), None)
    if index is None or source is target and chord.offset == offset:
        return False
    source.chords.pop(index)
    chord.offset = offset
    target.chords.append(chord)
    return True
