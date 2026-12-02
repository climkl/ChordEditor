"""One vector layout shared by export preview and PDF output."""

from dataclasses import dataclass, field
import os
from pathlib import Path
import tempfile

from PySide6.QtCore import QBuffer, QIODevice, QMarginsF, QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QPageLayout, QPageSize, QPainter, QPdfWriter, QTextLayout
from PySide6.QtPdf import QPdfDocument

from chord_editor.domain.document import Directive, LyricLine, Song
from chord_editor.domain.metadata import song_key
from chord_editor.domain.preferences import get_preference
from chord_editor.domain.sections import directive_parts, section_blocks
from chord_editor.ui.fonts import font_family
from chord_editor.ui.chord_text import chord_width, draw_chord


@dataclass(frozen=True)
class ExportOptions:
    columns: int = 1
    scale: int = 100
    include_chords: bool = True
    orientation: str = "portrait"
    include_key: bool = True
    text_weight: str = "regular"

    @classmethod
    def for_song(cls, song):
        saved = get_preference(song, "export", {})
        if not isinstance(saved, dict):
            return cls()
        return cls(columns=saved.get("columns") if saved.get("columns") in (1, 2) else 1,
                   scale=saved.get("scale") if type(saved.get("scale")) is int and 60 <= saved["scale"] <= 180 else 100,
                   include_chords=saved.get("include_chords") if type(saved.get("include_chords")) is bool else True,
                   orientation=saved.get("orientation") if saved.get("orientation") in ("portrait", "landscape") else "portrait",
                   include_key=saved.get("include_key") if type(saved.get("include_key")) is bool else True,
                   text_weight=saved.get("text_weight") if saved.get("text_weight") in ("regular", "light") else "regular")


@dataclass
class PrintRow:
    text: str
    kind: str
    height: float
    chords: list[tuple[float, str]]
    chord_levels: list[int] = field(default_factory=list)

    @property
    def extra_chord_levels(self) -> int:
        return max(self.chord_levels, default=0)


class PrintLayout:
    width, height, margin, gutter = 595.0, 842.0, 38.0, 24.0

    def __init__(self, song: Song, options: ExportOptions):
        if options.columns not in (1, 2) or not 60 <= options.scale <= 180:
            raise ValueError("Choose one or two columns and a scale between 60% and 180%.")
        self.options = options
        if options.text_weight not in ("regular", "light"):
            raise ValueError("Choose Regular or Light text weight.")
        self.row_gap = 4 * options.scale / 100
        self.section_gap = 20 * options.scale / 100
        if options.orientation not in ("portrait", "landscape"):
            raise ValueError("Choose portrait or landscape orientation.")
        self.width, self.height = (842.0, 595.0) if options.orientation == "landscape" else (595.0, 842.0)
        self.column_width = (self.width - self.margin * 2 - self.gutter * (options.columns - 1)) / options.columns
        self.fonts = {}
        family = font_family(song)
        for kind, size, bold in (("lyric", 11, False), ("chord", 10, True), ("section", 11, True), ("title", 18, True), ("meta", 9, False), ("footer", 9, False), ("instruction", 11, False)):
            font = QFont(family)
            font.setPixelSize(max(6, round(size * options.scale / 100)))
            text_weight = QFont.Weight.Light if options.text_weight == "light" else QFont.Weight.Normal
            font.setWeight(QFont.Weight.Bold if bold else text_weight)
            # Preserve fractional glyph advances on the PDF's point-based grid.
            # Screen hinting rounds small text to whole pixels and crowds letters.
            font.setHintingPreference(QFont.HintingPreference.PreferNoHinting)
            self.fonts[kind] = font
        self.fonts["instruction"].setItalic(True)
        self.metrics = {name: QFontMetricsF(font) for name, font in self.fonts.items()}
        self.title = "Untitled song"
        for line in song.lines:
            parts = directive_parts(line.source) if isinstance(line, Directive) else None
            if parts and parts[0] in ("title", "t"):
                self.title = parts[1] or self.title
                break
        self.key = song_key(song) if options.include_key else ""
        self.title_lines = self.wrap_text(self.title, self.width - self.margin * 2, "title")
        self.body_top = self.margin + len(self.title_lines) * self.line_height("title") + (20 if self.key else 10) + 12
        description_lines = [text for paragraph in song.description.split("\n")
                             for text in self.wrap_text(paragraph, self.column_width, "meta")] if song.description else []
        self.header_description_lines = description_lines if len(description_lines) * (self.line_height("meta") + 2) < self.height / 4 else []
        self.description_top = self.margin + len(self.title_lines) * self.line_height("title") + 4 + (20 if self.key else 0)
        if self.header_description_lines:
            self.body_top = self.description_top + len(description_lines) * (self.line_height("meta") + 2) + 24
        self.bottom = self.height - self.margin - 18
        self.footer_lines: list[str] = []
        if song.footer:
            for paragraph in song.footer.split("\n"):
                self.footer_lines.extend(self.wrap_text(paragraph, self.width - self.margin * 2, "footer"))
        self.footer_top = self.bottom - len(self.footer_lines) * self.line_height("footer")
        if self.footer_lines:
            self.bottom = self.footer_top - 12
            if self.bottom - self.body_top < 50:
                raise ValueError("The footer is too long to fit on each page. Shorten the footer or reduce the export scale.")
        self.pages: list[list[tuple[float, float, PrintRow]]] = [[]]
        self.paginate(song)
        self._pdf_data: bytes | None = None

    def line_height(self, kind):
        return max(self.metrics[kind].height(), self.fonts[kind].pixelSize() * 1.2)

    def lyric_baseline(self, has_chords: bool) -> float:
        if not has_chords:
            return self.metrics["lyric"].ascent()
        # Group the chord with its lyric, then leave air before the next pair.
        chord_bottom = self.metrics["chord"].ascent() + self.metrics["chord"].descent()
        lyric_top = self.metrics["lyric"].tightBoundingRect("Ag").top()
        return chord_bottom + 2 * self.options.scale / 100 - lyric_top

    def wrap_text(self, text, width, kind="lyric"):
        return [text[start:end] for start, end in self.text_ranges(text, width, kind)]

    def text_ranges(self, text, width, kind="lyric"):
        if not text:
            return [(0, 0)]
        metrics = self.metrics[kind]
        ranges = []
        start = 0
        while start < len(text):
            low, high = start + 1, len(text)
            end = low
            while low <= high:
                mid = (low + high) // 2
                if metrics.horizontalAdvance(text[start:mid]) <= width:
                    end, low = mid, mid + 1
                else:
                    high = mid - 1
            if end < len(text):
                space = text.rfind(" ", start, end)
                if space > start:
                    end = space + 1
            ranges.append((start, end))
            start = end
        return ranges

    def chord_only_rows(self, line: LyricLine):
        if not self.options.include_chords:
            return []
        rows = []
        tokens = []
        x = 0.0
        for token in line.chord_only_tokens():
            symbol = token if isinstance(token, str) else token.symbol
            width = chord_width(symbol, self.fonts["chord"])
            if tokens and x + width > self.column_width:
                rows.append(PrintRow("", "lyric", self.line_height("chord") + 2, tokens))
                tokens, x = [], 0.0
            tokens.append((x, symbol))
            x += width + 8
        if tokens:
            rows.append(PrintRow("", "lyric", self.line_height("chord") + 2, tokens))
        return rows

    def lyric_rows(self, line: LyricLine):
        if line.is_chord_only:
            return self.chord_only_rows(line)
        rows = []
        ranges = [(start, end, end == len(line.text)) for start, end in self.text_ranges(line.text, self.column_width)]
        while ranges:
            start, end, include_tail = ranges.pop(0)
            anchors = []
            if self.options.include_chords:
                for chord in line.chords:
                    if start <= chord.offset < end or include_tail and chord.offset == end:
                        anchors.append(chord)
            chords = []
            leading_rows = []
            last_right = 0.0
            text_layout = QTextLayout(line.text[start:end], self.fonts["lyric"])
            text_layout.beginLayout()
            text_line = text_layout.createLine()
            text_layout.endLayout()
            overflow = None
            for chord in sorted(anchors, key=lambda item: item.offset):
                offset, symbol = chord.offset, chord.symbol
                position = len(line.text[start:offset].encode("utf-16-le")) // 2
                x = text_line.cursorToX(position)[0] if text_line.isValid() else 0.0
                x = max(x, last_right)
                width = chord_width(symbol, self.fonts["chord"])
                if x + width > self.column_width:
                    if offset > start:
                        overflow = offset
                        break
                    if chords:
                        # An unusually long same-anchor group continues on a
                        # fresh row, keeping every symbol inside the column.
                        leading_rows.append(PrintRow("", "lyric", self.line_height("chord") + 2, chords))
                        chords = []
                        x = 0.0
                chords.append((x, symbol))
                last_right = x + width + 4 * self.options.scale / 100
            if overflow is not None:
                if overflow == end:
                    ranges[:0] = [(start, end, False), (end, end, True)]
                else:
                    tail = [(a + overflow, b + overflow, b + overflow == len(line.text))
                            for a, b in self.text_ranges(line.text[overflow:], self.column_width)]
                    ranges = [(start, overflow, False)] + tail
                continue
            height = self.lyric_baseline(bool(chords)) + self.metrics["lyric"].descent() + self.row_gap
            if not line.text and not chords:
                height *= 0.55
            rows.extend(leading_rows)
            rows.append(PrintRow(line.text[start:end], "lyric", height, chords))
        return rows

    def paginate(self, song):
        column, y = 0, self.body_top
        capacity = self.bottom - self.body_top
        if capacity < 50:
            raise ValueError("The title is too long to fit on the page at this scale.")
        groups = []
        if song.description and not self.header_description_lines:
            description_rows = []
            for paragraph in song.description.split("\n"):
                for text in self.wrap_text(paragraph, self.column_width, "meta"):
                    description_rows.append(PrintRow(text, "meta", self.line_height("meta") + 2, []))
            groups.append(description_rows)
        for block in section_blocks(song):
            rows = []
            if block.header_index is not None:
                for name in self.wrap_text(block.name, self.column_width, "section"):
                    rows.append(PrintRow(name, "section", self.line_height("section") + 5, []))
            for position, (index, line) in enumerate(block.rows):
                if isinstance(line, LyricLine):
                    line_rows = self.lyric_rows(line)
                    if line.is_chord_only and line_rows and position + 1 < len(block.rows):
                        next_index, next_line = block.rows[position + 1]
                        if (next_index == index + 1 and isinstance(next_line, LyricLine)
                                and next_line.text.strip() and not next_line.is_chord_only):
                            # Separate instrumental chords from the following sung phrase.
                            line_rows[-1].height += 12 * self.options.scale / 100
                    rows.extend(line_rows)
                elif isinstance(line, Directive):
                    parts = directive_parts(line.source)
                    if parts and parts[0] in ("comment_italic", "ci"):
                        for text in self.wrap_text(parts[1], self.column_width, "instruction"):
                            rows.append(PrintRow(text, "instruction", self.line_height("instruction") + 2, []))
            if rows:
                groups.append(rows)
        current_group = 0

        def page_limit():
            heights = [sum(row.height for row in rows) + self.section_gap for rows in groups[current_group:]]
            total = sum(heights)
            if self.options.columns == 2 and heights and total <= capacity * 2:
                prefix = 0
                for height in heights:
                    prefix += height
                    if prefix >= total / 2:
                        break
                return self.body_top + min(capacity, max(prefix, min(max(heights), capacity)))
            return self.bottom

        limit = page_limit()

        def advance():
            nonlocal column, y, limit
            column += 1
            if column == self.options.columns:
                self.pages.append([])
                column = 0
                limit = page_limit()
            y = self.body_top

        for current_group, rows in enumerate(groups):
            total = sum(row.height for row in rows)
            # Keep a section together when it fits in a fresh column.
            if y > self.body_top and total <= limit - self.body_top and y + total > limit:
                advance()
            elif len(rows) > 1 and rows[0].kind == "section" and y + rows[0].height + rows[1].height > limit:
                advance()
            for row in rows:
                if y + row.height > limit and y > self.body_top:
                    advance()
                x = self.margin + column * (self.column_width + self.gutter)
                self.pages[-1].append((x, y, row))
                y += row.height
            y += self.section_gap

    def draw_page(self, painter: QPainter, number: int):
        painter.save()
        painter.fillRect(QRectF(0, 0, self.width, self.height), QColor("white"))
        painter.setPen(QColor("black"))
        painter.setFont(self.fonts["title"])
        y = self.margin
        for text in self.title_lines:
            painter.drawText(QPointF(self.margin, y + self.metrics["title"].ascent()), text)
            y += self.line_height("title")
        if self.key:
            painter.setFont(self.fonts["meta"])
            painter.drawText(QPointF(self.margin, y + 12), f"Key: {self.key}")
        painter.setFont(self.fonts["meta"])
        for index, text in enumerate(self.header_description_lines):
            baseline = self.description_top + index * (self.line_height("meta") + 2) + self.metrics["meta"].ascent()
            painter.drawText(QPointF(self.margin, baseline), text)
        for x, y, row in self.pages[number]:
            painter.save()
            painter.setClipRect(QRectF(x, self.body_top, self.column_width, self.bottom - self.body_top))
            if row.chords:
                painter.setFont(self.fonts["chord"])
                for index, (offset, symbol) in enumerate(row.chords):
                    level = row.chord_levels[index] if row.chord_levels else 0
                    draw_chord(painter, x + offset, y + level * self.line_height("chord") + self.metrics["chord"].ascent(), symbol)
            painter.setFont(self.fonts[row.kind])
            baseline = self.lyric_baseline(bool(row.chords)) if row.kind == "lyric" else self.metrics[row.kind].ascent()
            baseline += row.extra_chord_levels * self.line_height("chord")
            painter.drawText(QPointF(x, y + baseline), row.text)
            painter.restore()
        if self.footer_lines:
            painter.setPen(QColor("#dce3df"))
            painter.drawLine(QPointF(self.margin, self.footer_top - 6),
                             QPointF(self.width - self.margin, self.footer_top - 6))
            painter.setFont(self.fonts["footer"])
            painter.setPen(QColor("#667085"))
            footer_y = self.footer_top
            for text in self.footer_lines:
                painter.drawText(QPointF(self.margin, footer_y + self.metrics["footer"].ascent()), text)
                footer_y += self.line_height("footer")
        painter.setFont(self.fonts["meta"])
        painter.setPen(QColor("#667085"))
        painter.drawText(QRectF(self.margin, self.height - self.margin, self.width - self.margin * 2, 16),
                         Qt.AlignmentFlag.AlignRight, f"{number + 1} / {len(self.pages)}")
        painter.restore()

    def page_image(self, number, width=680):
        # Preview the embedded fonts and glyph positions in the actual PDF.
        buffer = QBuffer()
        buffer.setData(self.pdf_data())
        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        document = QPdfDocument()
        try:
            document.load(buffer)
            if document.status() != QPdfDocument.Status.Ready:
                raise OSError("Could not load the PDF preview.")
            size = QSize(width, round(width * self.height / self.width))
            image = document.render(number, size)
            if image.isNull():
                raise OSError("Could not render the PDF preview.")
            return image
        finally:
            document.close()

    def export_pdf(self, path: Path):
        with tempfile.NamedTemporaryFile(dir=path.parent, suffix=".pdf", delete=False) as stream:
            temporary = Path(stream.name)
        try:
            self.write_pdf(temporary)
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)

    def write_pdf(self, path):
        Path(path).write_bytes(self.pdf_data())

    def pdf_data(self) -> bytes:
        if self._pdf_data is None:
            self._pdf_data = self._render_pdf()
        return self._pdf_data

    def _render_pdf(self) -> bytes:
        buffer = QBuffer()
        buffer.open(QIODevice.OpenModeFlag.WriteOnly)
        writer = QPdfWriter(buffer)
        writer.setResolution(72)
        orientation = QPageLayout.Orientation.Landscape if self.options.orientation == "landscape" else QPageLayout.Orientation.Portrait
        writer.setPageLayout(QPageLayout(QPageSize(QPageSize.PageSizeId.A4), orientation, QMarginsF(0, 0, 0, 0)))
        writer.setTitle(self.title)
        writer.setCreator("ChordEditor")
        painter = QPainter(writer)
        if not painter.isActive():
            raise OSError("Could not create the PDF file.")
        try:
            for number in range(len(self.pages)):
                if number and not writer.newPage():
                    raise OSError("Could not add a PDF page.")
                painter.save()
                painter.scale(writer.width() / self.width, writer.height() / self.height)
                self.draw_page(painter, number)
                painter.restore()
        finally:
            painter.end()
        del painter
        del writer
        return bytes(buffer.data())
