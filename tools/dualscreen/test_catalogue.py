import json
import tempfile
import unittest
from pathlib import Path
from PIL import Image
from build_catalogue import build, discover, resolve_field

class CatalogueTests(unittest.TestCase):
    def test_discover_parts_and_patch_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ("Game.pak", "Game_1.pak", "Patch2.pak", "Patch10.pak"):
                (root / name).touch()
            self.assertEqual([p.name for p in discover(root)],
                             ["Game.pak", "Patch2.pak", "Patch10.pak"])

    def test_inheritance_cycle(self):
        records = {"a": {"fields": {}, "parent": "b"},
                   "b": {"fields": {}, "parent": "a"}}
        self.assertEqual(resolve_field(records, "a", "Icon"), "")

    def test_catalogue_controller_atlas_localisation_and_inheritance(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            layer = root / "extracted"
            def write(rel, content):
                f = layer / rel
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_text(content, encoding="utf-8")
            write("Public/Shared/Stats/Generated/Data/Spell_Projectile.txt",
                  'new entry "Projectile_FireBolt"\ntype "SpellData"\n'
                  'data "Icon" "TestFire"\ndata "DisplayName" "hname;1"\n'
                  'new entry "Child"\ntype "SpellData"\nusing "Projectile_FireBolt"\n'
                  'new entry "Projectile_RayOfFrost"\ntype "SpellData"\ndata "Icon" "TestFrost"\n')
            write("Localization/English/english.xml",
                  '<contentList><content contentuid="hname">Synthetic name</content></contentList>')
            direct = layer / "Public/Game/GUI/Assets/ControllerUIIcons/skills_png/TestFire.png"
            direct.parent.mkdir(parents=True)
            Image.new("RGBA", (32, 32), "red").save(direct)
            atlas = layer / "Public/Shared/Assets/Textures/Icons/Atlas.dds"
            atlas.parent.mkdir(parents=True)
            image = Image.new("RGBA", (32, 16), "red")
            image.paste("blue", (16, 0, 32, 16))
            image.save(atlas)
            write("Public/Shared/GUI/Icons.lsx",
                  '<save><node id="TextureAtlasPath"><attribute id="Path" value="Assets/Textures/Icons/Atlas.dds"/></node>'
                  '<node id="IconUV"><attribute id="MapKey" value="TestFrost"/>'
                  '<attribute id="U1" value="0.5"/><attribute id="U2" value="1"/>'
                  '<attribute id="V1" value="0"/><attribute id="V2" value="1"/></node></save>')
            out = root / "output"
            report = build([layer], out)
            self.assertEqual(report["spells"]["Child"]["display_name"], "Synthetic name")
            self.assertEqual(report["spells"]["Child"]["image"], report["spells"]["Projectile_FireBolt"]["image"])
            self.assertTrue((out / "icons/fire_bolt.png").is_file())
            with Image.open(out / "icons/ray_of_frost.png") as icon:
                self.assertEqual(icon.size, (16, 16))
                self.assertEqual(icon.getpixel((0, 0)), (0, 0, 255, 255))
            self.assertIn("shield", report["missing_preview_aliases"])
            self.assertEqual(json.loads((out / "catalogue.json").read_text())["schema_version"], 1)

if __name__ == "__main__":
    unittest.main()
