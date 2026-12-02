"""Song structure and character-boundary chord anchors."""

from dataclasses import dataclass, field


@dataclass
class Chord:
    offset: int
    symbol: str


@dataclass
class BarMarker:
    """A view of a bar marker stored in a lyric line's text."""

    offset: int
    symbol: str


@dataclass
class LyricLine:
    text: str = ""
    chords: list[Chord] = field(default_factory=list)

    @property
    def is_chord_only(self) -> bool:
        """Whitespace and bar markers carry no sung lyrics."""
        return bool(self.chords or self.text.strip()) and not self.text.strip(" \t|:")

    def chord_only_tokens(self) -> list[Chord | str]:
        """Read chords and bar markers in character-boundary order."""
        return [item.symbol if isinstance(item, BarMarker) else item
                for item in self.chord_only_items()]

    def chord_only_items(self) -> list[Chord | BarMarker]:
        """Include text offsets so bar markers can be edited in place."""
        anchors: dict[int, list[Chord]] = {}
        for chord in self.chords:
            anchors.setdefault(chord.offset, []).append(chord)
        tokens: list[Chord | BarMarker] = []
        marker = ""
        for offset in range(len(self.text) + 1):
            if offset in anchors or offset == len(self.text) or self.text[offset].isspace():
                if marker:
                    tokens.append(BarMarker(offset - len(marker), marker))
                    marker = ""
                tokens.extend(anchors.get(offset, []))
            if offset < len(self.text) and not self.text[offset].isspace():
                marker += self.text[offset]
        return tokens

    def replace_text(self, new_text: str) -> None:
        """Map a single contiguous edit; deleted anchors stay at its boundary."""
        old = self.text
        start = 0
        while start < min(len(old), len(new_text)) and old[start] == new_text[start]:
            start += 1
        old_end, new_end = len(old), len(new_text)
        while old_end > start and new_end > start and old[old_end - 1] == new_text[new_end - 1]:
            old_end -= 1
            new_end -= 1
        delta = new_end - old_end
        for chord in self.chords:
            if chord.offset >= old_end:
                chord.offset += delta
            elif chord.offset >= start:
                chord.offset = start
        self.text = new_text


@dataclass
class Directive:
    """Preserve directives verbatim, including ones the UI does not understand."""

    source: str


@dataclass
class Song:
    lines: list[LyricLine | Directive] = field(default_factory=list)
    description: str = ""
    footer: str = ""
