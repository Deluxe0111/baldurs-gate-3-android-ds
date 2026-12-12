"""Build a local BG3 companion asset catalogue from owned game files.

Python 3.10+, Pillow, external LSLib Divine CLI. No game data is bundled.
"""
import argparse
import hashlib
import json
import re
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path
from PIL import Image

# Select only UI images, atlas maps, spell stats and English localisation.
FILTER = (r"(?i)(?:^|[/\\])(?:GUI[/\\]Assets[/\\](?:ControllerUIIcons[/\\]skills_png|Tooltips[/\\]Icons)"
          r"[/\\].+\.(?:dds|png)$|Assets[/\\]Textures[/\\]Icons[/\\].+\.dds$"
          r"|GUI[/\\][^/\\]+\.lsx$|Stats[/\\]Generated[/\\]Data[/\\]Spell_[^/\\]+\.txt$"
          r"|Localization[/\\]English[/\\].+\.(?:loca|xml)$)")
PREVIEW = {
    "attack": ("Target_MainHandAttack", "Target_WeaponAttack"),
    "fire_bolt": ("Projectile_FireBolt",),
    "ray_of_frost": ("Projectile_RayOfFrost",),
    "magic_missile": ("Projectile_MagicMissile",),
    "shield": ("Shout_Shield", "Target_Shield"),
    "healing_word": ("Target_HealingWord",),
    "dash": ("Shout_Dash",),
    "disengage": ("Shout_Disengage",),
    "hide": ("Shout_Hide",),
    "jump": ("Target_Jump", "Jump_Jump"),
    "help": ("Target_Help",),
    # End Turn is a UI command, not a spell. Leave text fallback.
}

def package_order(path):
    stem = path.stem.lower()
    if stem.startswith("patch"):
        nums = tuple(int(n) for n in re.findall(r"\d+", stem))
        return (2, nums, stem)
    rank = {"game": 0, "shared": 1, "shareddev": 2, "gustav": 3,
            "gustavdev": 4, "english": 5}.get(stem, 6)
    return (0, (rank,), stem)

def discover(data):
    candidates = [p for p in data.iterdir()
                  if p.is_file() and p.suffix.lower() == ".pak"]
    localisation = data / "Localization"
    if localisation.is_dir():
        candidates += [p for p in localisation.rglob("*")
                       if p.is_file() and p.suffix.lower() == ".pak"
                       and "english" in p.stem.lower()]
    # Do not open numbered segments separately when a base package exists.
    names = {(p.parent, p.stem.lower()) for p in candidates}
    result = []
    for p in candidates:
        match = re.fullmatch(r"(.+)_\d+", p.stem.lower())
        if match and (p.parent, match[1]) in names:
            continue
        result.append(p)
    return sorted(result, key=package_order)

def divine_run(divine, action, source, dest, extra=()):
    args = [str(divine), "-g", "bg3", "-a", action, "-s", str(source),
            "-d", str(dest), *extra]
    subprocess.run(args, check=True, cwd=divine.parent)

def extract(divine, data, root):
    paks = discover(data)
    if not paks:
        raise ValueError(f"No PAK files found in {data}")
    layers = []
    for i, pak in enumerate(paks):
        target = root / f"{i:04d}-{pak.stem}"
        target.mkdir()
        print(f"Extracting UI and stats: {pak.name}", flush=True)
        divine_run(divine, "extract-package", pak, target,
                   ("--use-regex", "-x", FILTER))
        layers.append(target)
    return layers

def paths(root):
    return sorted((p for p in root.rglob("*") if p.is_file()),
                  key=lambda p: p.as_posix().lower())

def parse_stats(path):
    records = {}
    current = None
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        line = line.strip()
        match = re.fullmatch(r'new entry "([^"]+)"', line)
        if match:
            current = {"fields": {}, "parent": None, "type": None}
            records[match[1]] = current
        elif current is not None:
            match = re.fullmatch(r'using "([^"]+)"', line)
            if match:
                current["parent"] = match[1]
            match = re.fullmatch(r'type "([^"]+)"', line)
            if match:
                current["type"] = match[1]
            match = re.fullmatch(r'data "([^"]+)" "(.*)"', line)
            if match:
                current["fields"][match[1]] = match[2]
    return records

def resolve_field(records, name, field):
    seen = set()
    while name in records and name not in seen:
        seen.add(name)
        record = records[name]
        if field in record["fields"]:
            return record["fields"][field]
        name = record["parent"]
    return ""

def attributes(node):
    return {a.get("id"): a.get("value", "") for a in node.findall("attribute")}

def atlas_entries(path):
    root = ET.parse(path).getroot()
    atlas = root.find(".//node[@id='TextureAtlasPath']")
    if atlas is None:
        return
    texture = attributes(atlas).get("Path", "")
    if not texture:
        return
    for node in root.findall(".//node[@id='IconUV']"):
        fields = attributes(node)
        try:
            uv = tuple(float(fields[k]) for k in ("U1", "V1", "U2", "V2"))
            if not (0 <= uv[0] < uv[2] <= 1 and 0 <= uv[1] < uv[3] <= 1):
                continue
            yield fields["MapKey"], texture, uv
        except (KeyError, ValueError):
            continue

def key(s):
    return s.replace("\\", "/").lower()

def icon_key(s):
    # Individual UI images may use the technical icon name or .png.dds.
    name = key(s).rsplit("/", 1)[-1]
    while name.endswith((".png", ".dds")):
        name = name.rsplit(".", 1)[0]
    return name

def collect(layers, divine=None):
    records, direct, atlas, textures, loc = {}, {}, {}, {}, {}
    warnings = []
    # Build merged path index first so patched textures override base textures.
    merged = {}
    for layer in layers:
        for p in paths(layer):
            merged[key(p.relative_to(layer).as_posix())] = p
    # Preserve package order for distinct stats paths and localisation files.
    for layer in layers:
        for p in paths(layer):
            rel = key(p.relative_to(layer).as_posix())
            if merged[rel] != p:
                continue
            if "/stats/generated/data/spell_" in "/" + rel and rel.endswith(".txt"):
                records.update(parse_stats(p))
            elif rel.endswith((".dds", ".png")):
                if "/assets/textures/icons/" in "/" + rel:
                    textures[rel] = p
                elif "/controlleruiicons/skills_png/" in "/" + rel:
                    direct[(icon_key(p.name), 0)] = p
                elif "/tooltips/icons/" in "/" + rel:
                    direct[(icon_key(p.name), 1)] = p
            elif "/localization/english/" in "/" + rel and rel.endswith((".loca", ".xml")):
                xml = p
                if p.suffix.lower() == ".loca":
                    if divine is None:
                        continue
                    xml = p.with_suffix(".converted.xml")
                    divine_run(divine, "convert-loca", p, xml)
                for node in ET.parse(xml).getroot().iter("content"):
                    if node.get("contentuid"):
                        loc[node.get("contentuid")] = "".join(node.itertext())
    # Resolve LSX paths relative to their Public/<module> directory first.
    for rel, p in merged.items():
        if not rel.endswith(".lsx") or "/gui/" not in "/" + rel:
            continue
        try:
            for name, texture, uv in atlas_entries(p):
                prefix = rel.rsplit("/gui/", 1)[0]
                ref = key(texture).lstrip("/")
                exact = textures.get(ref) or textures.get(prefix + "/" + ref)
                if exact is None:
                    matches = [v for k, v in textures.items() if k.endswith("/" + ref)]
                    exact = matches[0] if len(matches) == 1 else None
                if exact is not None:
                    atlas[icon_key(name)] = (exact, uv)
                else:
                    warnings.append(f"Unresolved atlas texture: {texture} ({p.name})")
        except ET.ParseError as exc:
            warnings.append(f"Invalid LSX {p.name}: {exc}")
    return records, direct, atlas, loc, sorted(set(warnings))

def save_icon(name, direct, atlas, destination):
    k = icon_key(name)
    # Try controller first, then tooltip, then atlas.
    candidates = [(direct[(k, rank)], None) for rank in (0, 1) if (k, rank) in direct]
    if k in atlas:
        candidates.append(atlas[k])
    errors = []
    for source, uv in candidates:
        try:
            with Image.open(source) as original:
                if uv:
                    w, h = original.size
                    box = tuple(round(n * scale) for n, scale in zip(uv, (w, h, w, h)))
                    if box[0] >= box[2] or box[1] >= box[3]:
                        raise ValueError("Empty atlas crop")
                    image = original.crop(box).convert("RGBA")
                else:
                    image = original.convert("RGBA")
                image.thumbnail((128, 128), Image.Resampling.LANCZOS)
                image.save(destination)
            return str(source.name), errors
        except (OSError, ValueError) as exc:
            errors.append(f"{source.name}: {exc}")
    return None, errors

def build(layers, output, divine=None):
    records, direct, atlas, loc, warnings = collect(layers, divine)
    if not records:
        raise ValueError("No spell stats found; check the PAKs and extraction filter.")
    icons = output / "icons"
    icons.mkdir(parents=True)
    catalogue, converted = {}, {}
    def translated(raw):
        return loc.get(raw.split(";", 1)[0])
    for name, record in sorted(records.items()):
        if record["type"] not in ("SpellData", None):
            continue
        icon = resolve_field(records, name, "Icon")
        if icon and icon not in converted:
            filename = "asset_" + hashlib.sha256(icon.encode()).hexdigest()[:24] + ".png"
            source, errors = save_icon(icon, direct, atlas, icons / filename)
            warnings.extend(errors)
            converted[icon] = filename if source else None
        display = resolve_field(records, name, "DisplayName")
        description = resolve_field(records, name, "Description")
        catalogue[name] = {"icon_id": icon or None, "image": converted.get(icon),
                           "display_name": translated(display), "display_name_handle": display or None,
                           "description": translated(description), "description_handle": description or None}
    preview = {}
    for alias, ids in PREVIEW.items():
        for spell in ids:
            entry = catalogue.get(spell)
            if entry and entry["image"]:
                shutil.copyfile(icons / entry["image"], icons / (alias + ".png"))
                preview[alias] = spell
                break
    report = {"schema_version": 1, "spells": catalogue, "preview_aliases": preview,
              "missing_preview_aliases": sorted(set(PREVIEW) - set(preview)),
              "warnings": sorted(set(warnings))}
    (output / "catalogue.json").write_text(json.dumps(report, ensure_ascii=False, indent=2),
                                           encoding="utf-8")
    print(f"{len(catalogue)} spells; {sum(v is not None for v in converted.values())} distinct icons; "
          f"{len(preview)}/{len(PREVIEW)} preview icons matched.")
    if not any(converted.values()):
        raise ValueError("No icons could be resolved/decoded; check extracted paths and DDS support.")
    return report

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--game", type=Path, help="BG3 installation or Data directory")
    source.add_argument("--unpacked", type=Path, help="Already extracted merged game assets")
    parser.add_argument("--divine", type=Path, help="Path to external Divine executable")
    parser.add_argument("--output", type=Path, default=Path("local-dualscreen/generated"))
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        parser.error("Output must be a new directory (choose another path to rebuild).")
    divine = args.divine.resolve() if args.divine else None
    if args.game and (not divine or not divine.is_file()):
        parser.error("--game requires a valid --divine executable")
    if args.divine and not divine.is_file():
        parser.error("--divine must point to an existing executable")
    output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="bg3-companion-", dir=output.parent) as tmp:
        work = Path(tmp)
        generated = work / "generated"
        if args.game:
            game = args.game.resolve()
            data = game / "Data" if (game / "Data").is_dir() else game
            layers = extract(divine, data, work)
        else:
            if not args.unpacked.is_dir():
                parser.error("--unpacked must be a directory")
            # Do not write converted localisation into the user's source tree.
            if divine:
                parser.error("For --unpacked, supply already converted XML localisation instead of --divine")
            layers = [args.unpacked.resolve()]
        build(layers, generated, divine)
        generated.rename(output)
    print(f"Local catalogue saved to {output}")

if __name__ == "__main__":
    main()
