"""A deliberately small, loss-conscious ChordPro reader and writer."""

import json

from chord_editor.domain.document import Chord, Directive, LyricLine, Song
from chord_editor.domain.sections import directive_parts

DESCRIPTION_META = "chordeditor_description"
FOOTER_META = "chordeditor_footer"
TEXT_METADATA = {DESCRIPTION_META: "description", FOOTER_META: "footer"}


class SourceError(ValueError):
    """Source cannot currently be represented as a visual song."""


def loads(source: str) -> Song:
    lines = []
    text_metadata = {"description": "", "footer": ""}
    seen_metadata: set[str] = set()
    for number, raw in enumerate(source.replace("\r\n", "\n").split("\n"), 1):
        stripped = raw.strip()
        parts = directive_parts(stripped)
        metadata_key = parts[1].split(maxsplit=1)[:1] if parts and parts[0] == "meta" else []
        if metadata_key and metadata_key[0] in TEXT_METADATA:
            key = metadata_key[0]
            name = TEXT_METADATA[key]
            if name in seen_metadata:
                raise SourceError(f"Line {number}: use one song {name} metadata directive.")
            try:
                value = json.loads(parts[1][len(key):].strip())
                if not isinstance(value, str):
                    raise ValueError(f"{name.title()} must be text")
            except ValueError as error:
                raise SourceError(f"Line {number}: the song {name} must be a JSON text string.") from error
            text_metadata[name] = value
            seen_metadata.add(name)
            continue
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
    return Song(lines, **text_metadata)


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
    for key, value in ((DESCRIPTION_META, song.description), (FOOTER_META, song.footer)):
        if not value:
            continue
        index = 0
        for source in result:
            parts = directive_parts(source)
            if not parts or parts[0] not in ("title", "t", "key", "meta"):
                break
            index += 1
        result.insert(index, "{meta: " + key + " " + json.dumps(value, ensure_ascii=False) + "}")
    return "\n".join(result)
