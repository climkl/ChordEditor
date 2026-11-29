"""Interpret section boundaries without changing the underlying ChordPro lines."""

from dataclasses import dataclass, field
import re

from chord_editor.domain.document import Directive, LyricLine, Song

HEADING = re.compile(r"^(verse|chorus|pre[- ]?chorus|bridge|tag|intro|outro|refrain|interlude|ending)(?:\s+(\d+[a-z]?))?\s*:?$", re.I)
DIRECTIVE = re.compile(r"^\{([\w]+)(?::\s*(.*?))?\}$")


def detect_heading(text: str) -> str | None:
    candidate = text.strip()
    if candidate.startswith("[") and candidate.endswith("]"):
        candidate = candidate[1:-1].strip()
    match = HEADING.fullmatch(candidate)
    if not match:
        return None
    name, number = match.groups()
    name = "Pre-Chorus" if re.fullmatch(r"pre[- ]?chorus", name, re.I) else name.title()
    return f"{name} {number}" if number else name


def directive_parts(source: str) -> tuple[str, str] | None:
    match = DIRECTIVE.fullmatch(source.strip())
    return (match[1].lower(), match[2] or "") if match else None


def section_name(source: str) -> str | None:
    parts = directive_parts(source)
    if not parts:
        return None
    key, value = parts
    if key not in ("comment", "c", "soc", "sov", "sob") and not key.startswith("start_of_"):
        return None
    if value.startswith("label="):
        value = value[6:].strip().strip('"\'')
    return value or {"soc": "Chorus", "sov": "Verse", "sob": "Bridge"}.get(key, key.removeprefix("start_of_").replace("_", " ").title())


def renamed_header(source: str, name: str) -> str:
    parts = directive_parts(source)
    key = parts[0] if parts else "comment"
    return f"{{{key}: {name}}}"


@dataclass
class SectionBlock:
    name: str = "Lyrics"
    header_index: int | None = None
    rows: list[tuple[int, LyricLine | Directive]] = field(default_factory=list)
    insert_index: int = 0


def section_blocks(song: Song) -> list[SectionBlock]:
    blocks: list[SectionBlock] = []
    current: SectionBlock | None = None
    for index, line in enumerate(song.lines):
        parts = directive_parts(line.source) if isinstance(line, Directive) else None
        if parts and parts[0] in ("title", "t", "key"):
            continue
        if parts and parts[0] == "meta" and parts[1].startswith("chordeditor_"):
            continue
        name = section_name(line.source) if isinstance(line, Directive) else None
        if name is not None:
            if current:
                current.insert_index = index
            current = SectionBlock(name, index, insert_index=index + 1)
            blocks.append(current)
        elif parts and (parts[0].startswith("end_of_") or parts[0] in ("eoc", "eov", "eob")):
            if current:
                current.insert_index = index
            current = None
        else:
            if current is None:
                current = SectionBlock(insert_index=index)
                blocks.append(current)
            current.rows.append((index, line))
            current.insert_index = index + 1
    return blocks


def insert_section(song: Song, index: int, name: str = "New section") -> None:
    """Insert at a section boundary while keeping existing lyrics in their section."""
    name = name.strip()
    if not name or any(char in name for char in "{}\n\r"):
        raise ValueError("Enter a section name.")
    block = next((item for item in section_blocks(song)
                  if (item.header_index if item.header_index is not None else item.rows[0][0]) == index), None)
    if index != len(song.lines) and block is None:
        raise ValueError("Choose a boundary between sections.")
    records = [Directive(f"{{comment: {name}}}"), LyricLine()]
    if block is not None and block.header_index is None:
        # A new heading would otherwise absorb the following unheaded lyrics.
        records.append(Directive(f"{{comment: {block.name}}}"))
    song.lines[index:index] = records
