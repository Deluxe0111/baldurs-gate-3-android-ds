"""Build local preview icons from user-extracted BG3 textures. No game assets are shipped."""
import argparse
import json
import re
from pathlib import Path
from PIL import Image

def build(source, mapping, output):
    source = source.resolve()
    output.mkdir(parents=True, exist_ok=True)
    entries = json.loads(mapping.read_text(encoding="utf-8"))
    if not isinstance(entries, dict):
        raise ValueError("mapping must be an object keyed by icon ID")
    for key, entry in entries.items():
        if not re.fullmatch(r"[a-z0-9_]+", key):
            raise ValueError(f"Invalid icon ID: {key}")
        path = (source / entry["file"]).resolve()
        if not path.is_relative_to(source):
            raise ValueError(f"Texture outside source: {path}")
        with Image.open(path) as original:
            image = original.convert("RGBA")
            if "crop" in entry:
                box = entry["crop"]
                if (len(box) != 4 or not all(type(n) is int for n in box)
                        or not (0 <= box[0] < box[2] <= image.width
                                and 0 <= box[1] < box[3] <= image.height)):
                    raise ValueError(f"Invalid crop for {key}")
                image = image.crop(tuple(box))
            image.thumbnail((128, 128), Image.Resampling.LANCZOS)
            image.save(output / (key + ".png"))
        print(f"Imported {key}")

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Directory of locally unpacked textures")
    parser.add_argument("mapping", type=Path, help="JSON icon mapping (optional pixel crop)")
    parser.add_argument("output", type=Path, help="Local output icons directory")
    args = parser.parse_args()
    build(args.source, args.mapping, args.output)

if __name__ == "__main__":
    main()
