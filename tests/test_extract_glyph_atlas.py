import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
ROM = ROOT / "23-236E6.bin"
sys.path.insert(0, str(ROOT))

import extract_glyph_atlas as atlas


class ExtractGlyphAtlasTests(unittest.TestCase):
    def test_scanline_addresses_and_composite_words_follow_rom_layout(self):
        rom = bytes(range(256)) * 128
        self.assertEqual(atlas.scanline_address(0x000, 0), 0x0000)
        self.assertEqual(atlas.scanline_address(0x000, 19), 0x0260)
        self.assertEqual(atlas.scanline_address(0x010, 0), 0x0280)
        self.assertEqual(atlas.scanline_address(0x24F, 0), 0x5A00 + 0x1E)
        glyph = atlas.composite_glyph(rom, 0x10)
        self.assertEqual(
            glyph[0],
            int.from_bytes(rom[0x280:0x282], "little"),
        )
        self.assertEqual(glyph[19], int.from_bytes(rom[0x4E0:0x4E2], "little"))

    @unittest.skipUnless(ROM.is_file(), "the original ROM is required")
    def test_cli_writes_all_banks_with_labeled_scanlines(self):
        with tempfile.TemporaryDirectory() as output:
            result = subprocess.run(
                [sys.executable, str(ROOT / "extract_glyph_atlas.py"), str(ROM),
                 "-o", output],
                check=True,
                capture_output=True,
                text=True,
            )
            paths = sorted(Path(output).glob("*.svg"))
            self.assertEqual(len(paths), 5)
            self.assertIn("Wrote 5 atlas SVGs", result.stdout)
            root = ET.parse(paths[0]).getroot()
            text = "".join(root.itertext())
            self.assertIn("0x0000", text)
            self.assertIn("0x0260", text)
            self.assertIn("E49 glyph records 000-07F", text)
            self.assertIn(">000<", ET.tostring(root, encoding="unicode"))
            self.assertIn(">07F<", ET.tostring(root, encoding="unicode"))
            last = ET.parse(paths[-1]).getroot()
            last_text = "".join(last.itertext())
            self.assertIn("E49 glyph records 200-24F", last_text)
            self.assertIn("0x5A00", last_text)

    def test_multiple_inputs_reject_output_collisions(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            first = directory / "same.bin"
            second = directory / "nested" / "same.bin"
            second.parent.mkdir()
            data = bytes(atlas.ROM_SIZE)
            first.write_bytes(data)
            second.write_bytes(data)
            result = subprocess.run(
                [sys.executable, str(ROOT / "extract_glyph_atlas.py"),
                 str(first), str(second), "-o", directory],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("same output names", result.stderr)
            self.assertFalse(list(directory.glob("*.svg")))

    def test_refuses_to_overwrite_any_atlas(self):
        with tempfile.TemporaryDirectory() as directory:
            directory = Path(directory)
            rom = directory / "font.bin"
            rom.write_bytes(bytes(atlas.ROM_SIZE))
            existing = atlas.output_paths(rom, directory)[2]
            existing.write_text("keep", encoding="utf-8")
            result = subprocess.run(
                [sys.executable, str(ROOT / "extract_glyph_atlas.py"),
                 str(rom), "-o", directory],
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("refusing to overwrite", result.stderr)
            self.assertEqual(existing.read_text(encoding="utf-8"), "keep")
            self.assertEqual(list(directory.glob("*.svg")), [existing])


if __name__ == "__main__":
    unittest.main()
