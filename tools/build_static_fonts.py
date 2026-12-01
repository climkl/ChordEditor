"""Build bundled static faces; development only: pip install fonttools.

Run from the repository root. Variable sources are verified against sources.json
and cached in tmp/font-sources. Runtime font loading needs no FontTools dependency.
"""

import hashlib
import json
from pathlib import Path
from urllib.request import urlopen

from fontTools.ttLib import TTFont
from fontTools.varLib.instancer import instantiateVariableFont


def build() -> None:
    root = Path("src/chord_editor/assets/fonts")
    manifest_path = root / "sources.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    cache = Path("tmp/font-sources")
    cache.mkdir(parents=True, exist_ok=True)
    result = []
    for entry in manifest:
        if "[" not in entry["file"] and "axes" not in entry:
            result.append(entry)
            continue
        source_hash = entry.get("source_sha256", entry["sha256"])
        cached = cache / (source_hash + ".ttf")
        if not cached.exists():
            original = root / entry["file"].replace("\\", "/")
            data = original.read_bytes() if original.exists() and "axes" not in entry else urlopen(entry["source"], timeout=30).read()
            if hashlib.sha256(data).hexdigest() != source_hash:
                raise ValueError(f"Source checksum mismatch: {entry['source']}")
            cached.write_bytes(data)
        weights = [entry["axes"]["wght"]] if "axes" in entry else [300, 400, 700]
        if weights == [400]:
            weights.append(300)
        for weight in weights:
            variable = TTFont(cached, recalcTimestamp=False)
            family = variable["name"].getDebugName(16) or variable["name"].getDebugName(1)
            italic = bool(variable["OS/2"].fsSelection & 1)
            style = {300: "Light", 400: "", 700: "Bold"}[weight] + ("Italic" if italic else "") or "Regular"
            axes = {axis.axisTag: axis.defaultValue for axis in variable["fvar"].axes}
            axes["wght"] = weight
            font = instantiateVariableFont(variable, axes, inplace=True)
            names = {1: family, 2: style, 3: f"{family}-{style}-ChordEditor-static",
                     4: f"{family} {style}", 6: family.replace(" ", "") + "-" + style,
                     16: family, 17: style}
            for name_id, value in names.items():
                font["name"].removeNames(nameID=name_id)
                for platform, encoding, language in ((3, 1, 0x409), (1, 0, 0)):
                    font["name"].setName(value, name_id, platform, encoding, language)
            relative = Path(entry["file"].replace("\\", "/")).parent / (family.replace(" ", "") + "-" + style + ".ttf")
            destination = root / relative
            font.save(destination)
            result.append({"file": str(relative), "source": entry["source"],
                           "source_sha256": source_hash, "axes": axes,
                           "sha256": hashlib.sha256(destination.read_bytes()).hexdigest()})
            print(destination)
        if "axes" not in entry:
            (root / entry["file"].replace("\\", "/")).unlink()
    unique = {entry["file"]: entry for entry in result}
    manifest_path.write_text(json.dumps(list(unique.values()), indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    build()
