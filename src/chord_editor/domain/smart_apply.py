"""Plan section chord transfers without mutating either section or importing Qt."""

from dataclasses import dataclass
import re

from chord_editor.domain.document import Chord, LyricLine
from chord_editor.domain.sections import SectionBlock


def map_anchor(source: str, target: str, offset: int) -> int:
    """Match relative word positions, retaining fractional positions inside words."""
    if source == target:
        return offset
    source_words = list(re.finditer(r"\S+", source))
    target_words = list(re.finditer(r"\S+", target))
    if not source_words or not target_words:
        return 0
    if offset >= len(source):
        return len(target)
    for index, word in enumerate(source_words):
        if offset < word.end():
            scale = (len(target_words) - 1) / max(1, len(source_words) - 1)
            target_index = int(index * scale + 0.5)
            destination = target_words[target_index]
            fraction = max(0, offset - word.start()) / len(word.group())
            end = destination.end()
            if index + 1 < len(source_words):
                next_word = target_words[int((index + 1) * scale + 0.5)]
                end = min(end, next_word.start())
            return destination.start() + round(fraction * (end - destination.start()))
    return len(target)


def lyric_rows(block: SectionBlock) -> list[tuple[int, LyricLine]]:
    """Ignore blank separators, instructions, and instrumental chord-only rows."""
    return [(index, line) for index, line in block.rows
            if isinstance(line, LyricLine) and line.text.strip(" \t|:")]


@dataclass
class ChordTransfer:
    line_index: int
    chords: list[Chord]


@dataclass
class SmartApplyPlan:
    transfers: list[ChordTransfer]
    source_lines: int
    target_lines: int
    kept_lines: int

    @property
    def chord_count(self) -> int:
        return sum(len(transfer.chords) for transfer in self.transfers)


def plan_smart_apply(source: SectionBlock, target: SectionBlock, *, replace: bool = False) -> SmartApplyPlan:
    """Pair sung lines in order; unmatched rows and chordless source rows stay intact.

    Existing target chords are kept unless replacement is explicitly requested.
    Every planned chord is a fresh object, including chords sharing an anchor.
    """
    if source == target:
        raise ValueError("Choose a different source section.")
    source_rows, target_rows = lyric_rows(source), lyric_rows(target)
    transfers = []
    kept = 0
    for (_, original), (index, destination) in zip(source_rows, target_rows):
        if not original.chords:
            continue
        if destination.chords and not replace:
            kept += 1
            continue
        chords = [Chord(map_anchor(original.text, destination.text, chord.offset), chord.symbol)
                  for chord in original.chords]
        if chords != destination.chords:
            transfers.append(ChordTransfer(index, chords))
    return SmartApplyPlan(transfers, len(source_rows), len(target_rows), kept)
