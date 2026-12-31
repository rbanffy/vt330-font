import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from fontTools.pens.pointInsidePen import PointInsidePen
from fontTools.ttLib import TTFont


ROOT = Path(__file__).resolve().parents[1]
ROM = ROOT / "23-236E6.bin"


def pixel(glyph_set, name, x, y):
    pen = PointInsidePen(glyph_set, (x * 50 + 25, 725 - y * 50))
    glyph_set[name].draw(pen)
    return pen.getResult()


@unittest.skipUnless(ROM.is_file(), "the original ROM is required")
class GeneratedFontTests(unittest.TestCase):
    def test_fonts_match_existing_pixel_outlines_and_mappings(self):
        with tempfile.TemporaryDirectory() as output:
            subprocess.run(
                [sys.executable, str(ROOT / "generate_fonts.py"), str(ROM),
                 "-o", output],
                check=True,
                capture_output=True,
                text=True,
            )
            for columns, width in ((80, 10), (132, 6)):
                with self.subTest(columns=columns):
                    original = TTFont(ROOT / f"vt330-{columns}.ttf")
                    generated = TTFont(Path(output) / f"vt330-{columns}.ttf")
                    self.assertEqual(original.getBestCmap(), generated.getBestCmap())
                    self.assertEqual(original["hmtx"].metrics, generated["hmtx"].metrics)
                    original_glyphs = original.getGlyphSet()
                    generated_glyphs = generated.getGlyphSet()
                    for name in original.getGlyphOrder():
                        for y in range(20):
                            for x in range(width):
                                self.assertEqual(
                                    pixel(original_glyphs, name, x, y),
                                    pixel(generated_glyphs, name, x, y),
                                    f"{name} pixel ({x}, {y})",
                                )

    def test_experimental_fonts_extract_and_align_each_ascii_glyph(self):
        variants = (
            ("10x20-alternate", 10, 0x190, 0, 20, 0),
            ("10x12-upper", 10, 0x1F0, 0, 12, 5),
            ("10x7-lower", 10, 0x1F0, 13, 20, -4),
            ("6x10-upper", 6, 0x190, 0, 10, 7),
            ("6x9-lower", 6, 0x190, 11, 20, -2),
        )
        rom = ROM.read_bytes()
        with tempfile.TemporaryDirectory() as output:
            subprocess.run(
                [sys.executable, str(ROOT / "generate_fonts.py"), str(ROM),
                 "-o", output, "--experimental"],
                check=True, capture_output=True, text=True,
            )
            for suffix, width, base, first, last, shift in variants:
                with self.subTest(variant=suffix):
                    font = TTFont(Path(output) / f"vt330-experimental-{suffix}.ttf")
                    cmap = font.getBestCmap()
                    self.assertEqual(set(cmap), set(range(0x20, 0x7F)))
                    glyphs = font.getGlyphSet()
                    for code in range(0x20, 0x7F):
                        slot = base + code - 0x20
                        self.assertEqual(cmap[code], f"rom{slot:03X}")
                        expected = set()
                        for row in range(first, last):
                            offset = (slot // 16) * 640 + row * 32 + (slot % 16) * 2
                            word = int.from_bytes(rom[offset:offset + 2], "little")
                            bits = word if width == 10 else word >> 10
                            expected.update((x, row + shift) for x in range(width)
                                            if bits & (1 << x))
                        actual = {(x, y) for y in range(20) for x in range(width)
                                  if pixel(glyphs, cmap[code], x, y)}
                        self.assertEqual(actual, expected, f"{suffix} U+{code:04X}")

    def test_refuses_to_overwrite_and_rejects_bad_rom(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory)
            existing = output / "vt330-80.ttf"
            existing.write_bytes(b"keep")
            command = [sys.executable, str(ROOT / "generate_fonts.py")]
            result = subprocess.run(
                command + [str(ROM), "-o", directory], capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("refusing to overwrite", result.stderr)
            self.assertEqual(existing.read_bytes(), b"keep")
            bad_rom = output / "bad.bin"
            bad_rom.write_bytes(b"invalid")
            result = subprocess.run(
                command + [str(bad_rom), "-o", directory], capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("expected a 32768-byte ROM", result.stderr)

    def test_experimental_collision_does_not_create_other_fonts(self):
        with tempfile.TemporaryDirectory() as directory:
            existing = Path(directory) / "vt330-experimental-10x12-upper.ttf"
            existing.write_bytes(b"keep")
            result = subprocess.run(
                [sys.executable, str(ROOT / "generate_fonts.py"), str(ROM),
                 "-o", directory, "--experimental"],
                capture_output=True, text=True,
            )
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("refusing to overwrite", result.stderr)
            self.assertEqual(existing.read_bytes(), b"keep")
            self.assertEqual(list(Path(directory).iterdir()), [existing])


if __name__ == "__main__":
    unittest.main()
