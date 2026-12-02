"""Best-effort conversion of selectable-text PDF chord charts.

PDF coordinates are temporary extraction data. Songs retain only ordinary
character-boundary chord anchors; unrecognized rows remain literal lyrics.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
import logging
from pathlib import Path
import re
from statistics import median
from threading import get_ident

import pdfplumber
from pdfplumber.page import Page
from pdfplumber.utils.exceptions import PdfminerException
from pdfplumber.utils.text import LIGATURES

from chord_editor.domain.document import Chord, Directive, LyricLine, Song
from chord_editor.domain.metadata import normalize_key
from chord_editor.domain.sections import section_name
from chord_editor.services.pdf_sections import detect_pdf_heading as detect_heading


CHORD = re.compile(
    r"[A-G][#b♯♭]?(?:(?:maj|min|dim|aug|sus|add|omit|no|m|M|Δ|ø|°|\+|-|[#b♯♭]|\d+|[(),])+)?"
    r"(?:/[A-G][#b♯♭]?)?"
)


@contextmanager
def _quiet_missing_font_bbox() -> Iterator[None]:
    """Omit pdfminer's recoverable missing-box warning for this import only."""
    thread = get_ident()

    class MissingFontBoxFilter(logging.Filter):
        def filter(self, record: logging.LogRecord) -> bool:
            return not (
                record.thread == thread
                and record.getMessage() == (
                    "Could not get FontBBox from font descriptor because "
                    "None cannot be parsed as 4 floats"
                )
            )

    logger = logging.getLogger("pdfminer.pdffont")
    warning_filter = MissingFontBoxFilter()
    logger.addFilter(warning_filter)
    try:
        yield
    finally:
        logger.removeFilter(warning_filter)


@dataclass
class Word:
    text: str
    x: float
    end: float
    top: float
    bottom: float
    positions: list[float]


@dataclass
class Row:
    words: list[Word]

    @property
    def top(self) -> float:
        return min(word.top for word in self.words)

    @property
    def bottom(self) -> float:
        return max(word.bottom for word in self.words)

    @property
    def height(self) -> float:
        return self.bottom - self.top

    @property
    def text(self) -> str:
        return " ".join(word.text for word in self.words)

    @property
    def chord_parts(self) -> tuple[list[Word], str] | None:
        """Recognize annotated chord rows without losing their non-chord text.

        Parenthesized notes may surround or interrupt the chords. Other text
        requires at least three chords making up two thirds of the remaining
        words, so a stray A or C in an ordinary lyric is not enough evidence.
        """
        chords: list[Word] = []
        notes: list[str] = []
        extra_words = 0
        index = 0
        while index < len(self.words):
            word = self.words[index]
            if CHORD.fullmatch(word.text):
                chords.append(word)
            elif word.text.startswith("("):
                end = index
                while end < len(self.words) and not self.words[end].text.endswith(")"):
                    end += 1
                note = " ".join(item.text for item in self.words[index:end + 1])
                if not re.fullmatch(r"\([^(){}\r\n]+\)", note):
                    return None
                notes.append(note)
                index = end
            elif any(char in word.text for char in "(){}"):
                return None
            else:
                notes.append(word.text)
                extra_words += 1
            index += 1
        if not chords or (extra_words and (len(chords) < 3 or len(chords) < extra_words * 2)):
            return None
        return chords, " ".join(notes)

    @property
    def is_chords(self) -> bool:
        return self.chord_parts is not None

    def lyric(self) -> tuple[LyricLine, list[float]]:
        positions: list[float] = []
        for index, word in enumerate(self.words):
            if index:
                positions.append(self.words[index - 1].end)
            positions.extend(word.positions)
        positions.append(self.words[-1].end)
        return LyricLine(self.text), positions


def _rows(page: Page, *, check_columns: bool = True) -> list[Row]:
    words = []
    for item in page.dedupe_chars().extract_words(
        x_tolerance=1.5, y_tolerance=3, return_chars=True,
    ):
        if not item["upright"]:
            raise ValueError("Rotated PDF text is not supported. Import a chart with horizontal text.")
        # A PDF glyph can represent more than one Unicode character.
        positions = [float(char["x0"]) for char in item["chars"]
                     for _ in LIGATURES.get(char["text"], char["text"])]
        words.append(Word(item["text"], item["x0"], item["x1"],
                          item["top"], item["bottom"], positions))
    rows: list[Row] = []
    for word in sorted(words, key=lambda word: (word.bottom, word.x)):
        if rows and abs(word.bottom - rows[-1].bottom) <= 3:
            rows[-1].words.append(word)
        else:
            rows.append(Row([word]))
    for row in rows:
        row.words.sort(key=lambda word: word.x)
    # Refuse obvious columns rather than silently interleaving unrelated verses.
    divided = 0
    for row in rows:
        if row.is_chords:
            continue
        for index, (left, right) in enumerate(zip(row.words, row.words[1:])):
            if (left.end < page.width * .55 and right.x > page.width * .45
                    and right.x - left.end > page.width * .12
                    and index >= 1 and len(row.words) - index - 1 >= 2):
                divided += 1
                break
    if check_columns and divided >= 3:
        raise ValueError("This PDF appears to have multiple columns that could not be separated reliably. Export a single-column chart and try again.")
    return rows


def _page_regions(page: Page) -> list[list[Row]]:
    """Keep shared page matter once, reading two chart columns in order.

    Require section labels in both halves and an empty central gutter. This
    avoids treating chord spacing or an ordinary indented lyric as columns.
    Unknown layouts retain the existing conservative import/error behavior.
    """
    rows = _rows(page, check_columns=False)
    middle = (page.bbox[0] + page.bbox[2]) / 2
    labels: list[list[Row]] = [[], []]
    for row in rows:
        for side in (0, 1):
            words = [word for word in row.words if (word.x >= middle) == bool(side)]
            if words and detect_heading(Row(words).text):
                labels[side].append(Row(words))
    if not all(labels):
        return [_rows(page)]
    left_start = min(row.words[0].x for row in labels[0])
    right_start = min(row.words[0].x for row in labels[1])
    if right_start - left_start < page.width * .3:
        return [_rows(page)]
    top = min(row.top for group in labels for row in group)
    # A section can continue at the top of the other column, above the first
    # printed heading. Include its chords and lyrics in column reading order;
    # cropping at the heading can also drop a lyric that straddles that edge.
    top = min([top, *(row.top for row in rows if row.is_chords and row.top < top)])
    # Copyright/license rows span the page and must follow both columns.
    footer = next((row for row in rows if row.top > top
                   and _is_footer(row.text)), None)
    bottom = footer.top if footer else page.bbox[3]
    body = [word for row in rows for word in row.words if top <= word.top < bottom]
    if any(word.x < middle < word.end for word in body):
        return [_rows(page)]
    left_edge = max((word.end for word in body if word.x < middle), default=middle)
    right_edge = min((word.x for word in body if word.x >= middle), default=middle)
    if right_edge - left_edge < 12:
        return [_rows(page)]
    x0, y0, x1, y1 = page.bbox
    regions = []
    if top > y0:
        regions.append(_rows(page.within_bbox((x0, y0, x1, top)), check_columns=False))
    for start, end in ((x0, middle), (middle, x1)):
        regions.append(_rows(page.within_bbox((start, top, end, bottom)), check_columns=False))
    if bottom < y1:
        regions.append(_rows(page.within_bbox((x0, bottom, x1, y1)), check_columns=False))
    return [region for region in regions if region]


def _title(row: Row) -> Directive | None:
    if any(char in row.text for char in "{}\r\n"):
        return None
    return Directive(f"{{title: {row.text}}}")


def _is_metadata(text: str) -> bool:
    return bool(re.match(r"Key\s*[:\-–]", text, re.I)) or _is_footer(text)


def _is_footer(text: str) -> bool:
    return bool(re.match(r"(?:CCLI\b|©|Copyright\b|Page\s+\d|For use solely\b|All rights reserved\b)", text, re.I)
                or re.fullmatch(r"\d+\s*/\s*\d+", text))


def _is_page_header(row: Row, page: Page) -> bool:
    """Recognize top-right pagination, including 'Song title - 2'."""
    x0, y0, x1, y1 = page.bbox
    if row.top > y0 + (y1 - y0) * .075 or row.words[0].x < (x0 + x1) / 2:
        return False
    counter = r"(?:Page\s+)?\d+(?:\s*(?:/|of)\s*\d+)?"
    if re.fullmatch(counter, row.text, re.I):
        return True
    return bool(re.fullmatch(r".+\s+[-–—]\s*" + counter, row.text, re.I))


def _instrumental(text: str) -> LyricLine | None:
    if "|" not in text and "." not in text:
        return None
    tokens = list(re.finditer(r"[|:]+|\.+|[^\s|:.]+", text))
    if not all(re.fullmatch(r"[|:.]+", item[0]) or CHORD.fullmatch(item[0]) for item in tokens):
        return None
    line = LyricLine()
    previous = 0
    for item in tokens:
        line.text += text[previous:item.start()]
        if CHORD.fullmatch(item[0]):
            line.chords.append(Chord(len(line.text), item[0]))
        elif not item[0].startswith("."):
            line.text += item[0]
        previous = item.end()
    line.text += text[previous:]
    return line if line.chords else None


def _append_page(song: Song, rows: list[Row], *, first_page: bool,
                 notes: list[str], footers: list[str], collect_preamble: bool) -> None:
    title_index = None
    footer_started = False
    if first_page and rows:
        first = rows[0]
        heights = [row.height for row in rows[1:]]
        if (not first.is_chords and not detect_heading(first.text) and not _is_metadata(first.text)
                and ((heights and first.height >= median(heights) * 1.2)
                     or (len(rows) > 1 and detect_heading(rows[1].text)))):
            title = _title(first)
            if title:
                song.lines[0] = title
                title_index = 0
    index = 0
    while index < len(rows):
        row = rows[index]
        if index == title_index:
            index += 1
            continue
        heading = detect_heading(row.text)
        key = re.fullmatch(r"Key\s*[:\-–]\s*([^|]+)(\|.*)?", row.text, re.I)
        if footer_started or _is_footer(row.text):
            footers.append(row.text)
            footer_started = True
        elif heading:
            collect_preamble = False
            song.lines.append(Directive(f"{{comment: {heading}}}"))
        elif key:
            try:
                song.lines.append(Directive(f"{{key: {normalize_key(key[1])}}}"))
                if key[2]:
                    notes.append(row.text)
            except ValueError:
                notes.append(row.text)
        elif (instrumental := _instrumental(row.text)) is not None:
            collect_preamble = False
            song.lines.append(instrumental)
        elif row.is_chords:
            collect_preamble = False
            chord_words, instruction = row.chord_parts
            following = rows[index + 1] if index + 1 < len(rows) else None
            # Font boxes can overlap slightly even when the printed chord and
            # lyric glyphs are on distinct rows. Use the extraction tolerance
            # for that overlap; never pair across pages or structural breaks.
            if (following and not following.is_chords and not detect_heading(following.text)
                    and not _is_metadata(following.text)
                    and -3 <= following.top - row.bottom <= max(18, row.height * 1.5)):
                line, positions = following.lyric()
                line.chords = [Chord(min(range(len(positions)),
                                         key=lambda offset: abs(positions[offset] - word.x)), word.text)
                               for word in chord_words]
                song.lines.append(line)
                index += 1
            else:
                song.lines.append(LyricLine("", [Chord(0, word.text) for word in chord_words]))
            if instruction:
                song.lines.append(LyricLine(instruction))
        elif collect_preamble:
            notes.append(row.text)
        else:
            song.lines.append(LyricLine(row.text))
        index += 1


def import_pdf(path: Path) -> Song:
    """Create a new song without changing or linking to the original PDF."""
    title = path.stem.replace("{", "(").replace("}", ")").replace("\n", " ").replace("\r", " ")
    song = Song([Directive(f"{{title: {title}}}")])
    found_text = False
    notes: list[str] = []
    footer_blocks: list[str] = []
    try:
        with _quiet_missing_font_bbox(), pdfplumber.open(path) as document:
            for number, page in enumerate(document.pages, 1):
                regions = _page_regions(page)
                if not any(regions) and page.images:
                    raise ValueError(f"Page {number} has no selectable text. Scanned PDFs need OCR, which is not supported yet.")
                has_sections = any(detect_heading(row.text) for rows in regions for row in rows)
                page_footers: list[str] = []
                for rows in regions:
                    # Pagination is layout, not lyrics or reusable notes.
                    rows = [row for row in rows if not _is_page_header(row, page) and not (
                        row.top >= page.height * .85
                        and re.fullmatch(r"(?:Page\s+)?\d+\s*(?:/|of)\s*\d+", row.text, re.I))]
                    if rows:
                        collect_preamble = has_sections and not any(
                            isinstance(line, Directive) and section_name(line.source) is not None for line in song.lines)
                        _append_page(song, rows, first_page=not found_text,
                                     notes=notes, footers=page_footers, collect_preamble=collect_preamble)
                        found_text = True
                footer = "\n".join(page_footers)
                if footer and footer not in footer_blocks:
                    footer_blocks.append(footer)
                page.close()
    except PdfminerException as error:
        raise ValueError("This PDF could not be read. It may be damaged or password-protected.") from error
    if not found_text:
        raise ValueError("This PDF has no selectable text. Scanned PDFs need OCR, which is not supported yet.")
    song.description = "\n".join(notes)
    song.footer = "\n\n".join(footer_blocks)
    return song
