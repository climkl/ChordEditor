"""UTF-8 song IO, including safe replacement on save."""

import os
from pathlib import Path
import tempfile


def read_song(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def write_song(path: Path, source: str) -> None:
    temporary = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", newline="\n",
                                         dir=path.parent, delete=False) as stream:
            temporary = Path(stream.name)
            stream.write(source)
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)
