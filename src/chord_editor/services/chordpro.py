"""A deliberately small, loss-conscious ChordPro reader and writer."""

from chord_editor.domain.document import Chord, Directive, LyricLine, Song


class SourceError(ValueError):
    """Source cannot currently be represented as a visual song."""


def loads(source: str) -> Song:
    lines = []
    for number, raw in enumerate(source.replace("\r\n", "\n").split("\n"), 1):
        stripped = raw.strip()
        if stripped.startswith("#") or (stripped.startswith("{") and stripped.endswith("}")):
            lines.append(Directive(raw))
            continue
        text: list[str] = []
        chords = []
        index = 0
        while index < len(raw):
            char = raw[index]
            if char == "\\" and index + 1 < len(raw) and raw[index + 1] in "[]{}\\#":
                text.append(raw[index + 1])
                index += 2
            elif char in "{}":
                raise SourceError(f"Line {number}: directives must occupy a complete line.")
            elif char == "[":
                end = raw.find("]", index + 1)
                if end == -1:
                    raise SourceError(f"Line {number}: close the chord with ].")
                symbol = raw[index + 1:end]
                if not symbol.strip() or "[" in symbol:
                    raise SourceError(f"Line {number}: enter a chord between the brackets.")
                chords.append(Chord(len(text), symbol))
                index = end + 1
            elif char == "]":
                raise SourceError(f"Line {number}: unexpected ].")
            else:
                text.append(char)
                index += 1
        lines.append(LyricLine("".join(text), chords))
    return Song(lines)


def dumps(song: Song) -> str:
    result = []
    for line in song.lines:
        if isinstance(line, Directive):
            result.append(line.source)
            continue
        anchors: dict[int, list[str]] = {}
        for chord in line.chords:
            if not 0 <= chord.offset <= len(line.text):
                raise ValueError("Chord anchor is outside its lyric line.")
            anchors.setdefault(chord.offset, []).append(chord.symbol)
        parts = []
        for offset in range(len(line.text) + 1):
            parts.extend(f"[{symbol}]" for symbol in anchors.get(offset, []))
            if offset < len(line.text):
                char = line.text[offset]
                parts.append(("\\" if char in "[]{}\\#" else "") + char)
        result.append("".join(parts))
    return "\n".join(result)
