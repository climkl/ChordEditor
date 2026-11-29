"""Import literal lyrics from UTF-8 text and Word documents."""

from pathlib import Path
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from chord_editor.domain.document import Directive, LyricLine, Song
from chord_editor.domain.sections import detect_heading

WORD = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def docx_text(path: Path) -> str:
    """Read body paragraphs in document order, including paragraphs in tables."""
    try:
        with ZipFile(path) as archive:
            root = ElementTree.fromstring(archive.read("word/document.xml"))
    except (BadZipFile, KeyError, ElementTree.ParseError, RuntimeError, NotImplementedError) as error:
        raise ValueError("This file could not be read as a Word .docx document.") from error
    body = root.find(f"{WORD}body")
    if body is None:
        raise ValueError("The Word document has no document body.")
    paragraphs = []
    for paragraph in body.iter(f"{WORD}p"):
        parts = []
        for element in paragraph.iter():
            if element.tag == f"{WORD}t":
                parts.append(element.text or "")
            elif element.tag == f"{WORD}tab":
                parts.append("\t")
            elif element.tag in (f"{WORD}br", f"{WORD}cr"):
                parts.append("\n")
        paragraphs.append("".join(parts))
    return "\n".join(paragraphs)


def import_document(path: Path) -> Song:
    """Create a new unsaved song; document text is never treated as markup."""
    suffix = path.suffix.lower()
    if suffix == ".txt":
        text = path.read_text(encoding="utf-8-sig")
    elif suffix == ".docx":
        text = docx_text(path)
    else:
        raise ValueError("Choose a .txt or .docx document to import.")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return analyze_lyrics(text, path.stem)


def analyze_lyrics(text: str, fallback_title: str) -> Song:
    """Recognize whole-line section labels, keeping repeated sections distinct."""
    raw_lines = text.split("\n")
    nonempty = [index for index, line in enumerate(raw_lines) if line.strip()]
    title = fallback_title
    title_index = None
    # A line immediately before the first explicit heading is usually the title.
    if len(nonempty) >= 2:
        first, second = nonempty[:2]
        if not detect_heading(raw_lines[first]) and detect_heading(raw_lines[second]):
            title, title_index = raw_lines[first].strip(), first
    title = title.replace("{", "(").replace("}", ")").replace("\n", " ").replace("\r", " ")
    lines: list[Directive | LyricLine] = [Directive(f"{{title: {title}}}")]
    for index, text_line in enumerate(raw_lines):
        if index == title_index:
            continue
        heading = detect_heading(text_line)
        lines.append(Directive(f"{{comment: {heading}}}") if heading else LyricLine(text_line))
    return Song(lines)
