"""Recognize complete printed section labels without guessing from lyrics."""

import re

from chord_editor.domain.sections import detect_heading


PDF_HEADING = re.compile(
    r"(verse|chorus|pre\s*-?\s*chorus|post\s*-?\s*chorus|bridge|tag|intro|outro|"
    r"refrain|interlude|ending|instrumental|turnaround|vamp|solo|breakdown)"
    r"\s*(\d+[a-z]?)?", re.I,
)


def detect_pdf_heading(text: str) -> str | None:
    """Accept compact numbering and wrappers, but require the whole label."""
    heading = detect_heading(text)
    if heading:
        return heading
    candidate = text.strip().rstrip(":").strip()
    if len(candidate) >= 2 and (candidate[0], candidate[-1]) in (("[", "]"), ("(", ")")):
        candidate = candidate[1:-1].strip()
    match = PDF_HEADING.fullmatch(candidate)
    if not match:
        return None
    name, number = match.groups()
    name = re.sub(r"^(pre|post)\s*-?\s*chorus$", r"\1-Chorus", name, flags=re.I).title()
    return f"{name} {number}" if number else name
