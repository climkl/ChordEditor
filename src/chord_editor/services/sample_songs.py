"""Locate bundled ChordPro samples and prepare editable user copies."""

from pathlib import Path
from shutil import copyfile


def sample_directory() -> Path:
    packaged = Path(__file__).resolve().parents[1] / "assets" / "samples"
    if packaged.is_dir():
        return packaged
    return Path(__file__).resolve().parents[3] / "samples"


def prepare_samples(destination: Path) -> list[str]:
    """Copy samples once, preserving any edits to existing user copies."""
    paths = []
    for source in sorted(sample_directory().glob("*.cho"), key=lambda p: p.name.casefold()):
        if not source.is_file():
            continue
        destination.mkdir(parents=True, exist_ok=True)
        target = destination / source.name
        if not target.exists():
            copyfile(source, target)
        paths.append(str(target.resolve()))
    return paths
