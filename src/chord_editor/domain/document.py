"""Song structure and character-boundary chord anchors."""

from dataclasses import dataclass, field


@dataclass
class Chord:
    offset: int
    symbol: str


@dataclass
class LyricLine:
    text: str = ""
    chords: list[Chord] = field(default_factory=list)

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
