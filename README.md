# vt330-font

TrueType fonts reconstructed from the DEC VT-330 E49 character ROM.

## Files

- `vt330-80.ttf` — the 10-pixel-wide font used by 80-column text mode.
- `vt330-132.ttf` — the 6-pixel-wide font used by 132-column text mode.
- `vt330-10x20-alternate.ttf` — alternate 10×20 graphics font.
- `vt330-10x12-upper.ttf` and `vt330-10x7-lower.ttf` — vertically packed
  10-pixel graphics fonts.
- `vt330-6x10-upper.ttf` and `vt330-6x9-lower.ttf` — vertically packed
  6-pixel graphics fonts.
- `23-236E6.bin` — the 32 KiB E49 character ROM used as the generator input.
- `generate_fonts.py` — reconstructs all seven fonts from the ROM.
- `extract_glyph_atlas.py` — extracts every paired 16×20 bitmap record as
  labeled, dependency-free SVG atlases.

The general VT330/VT340 firmware, schematic, PAL, framebuffer, ReGIS,
Tektronix, and CPU reverse-engineering work now lives in
[`vt340-reverse-engineering`](https://github.com/rbanffy/vt340-reverse-engineering).

## Generate the fonts

Install the Python dependency:

```sh
python3 -m pip install -r requirements.txt
```

Create an output directory and generate all seven fonts:

```sh
mkdir -p generated
python3 generate_fonts.py 23-236E6.bin -o generated
```

The output directory must already exist. The generator refuses to overwrite
existing fonts. This writes the two normal terminal-text fonts and five
additional graphics-era ROM fonts.

## Generate SVG glyph atlases

Create an output directory and extract the complete paired-record region:

```sh
mkdir -p atlases
python3 extract_glyph_atlas.py 23-236E6.bin -o atlases
```

This writes 5 SVG images. Each atlas contains 8 rows of 16 glyph blocks,
separated by a small gap and ordered by ROM record number. Each atlas shows the
10-bit and 6-bit fields side by side as a composite 16×20 glyph. Record numbers
appear above the glyphs, and the first and last physical byte addresses for
every scanline appear at the block edges. Multiple 32 KiB ROM images can be
supplied; their filename stems must be unique to avoid output collisions.

### Atlas images

#### Records `0x000`-`0x07F`

![E49 composite glyph atlas, records 0x000-0x07F](atlases/23-236E6-glyph-atlas-00.svg)

#### Records `0x080`-`0x0FF`

![E49 composite glyph atlas, records 0x080-0x0FF](atlases/23-236E6-glyph-atlas-01.svg)

#### Records `0x100`-`0x17F`

![E49 composite glyph atlas, records 0x100-0x17F](atlases/23-236E6-glyph-atlas-02.svg)

#### Records `0x180`-`0x1FF`

![E49 composite glyph atlas, records 0x180-0x1FF](atlases/23-236E6-glyph-atlas-03.svg)

#### Records `0x200`-`0x24F`

![E49 composite glyph atlas, records 0x200-0x24F](atlases/23-236E6-glyph-atlas-04.svg)

## ROM layout

The first `0x5C80` bytes of E49 contain 592 paired bitmap records. For record
`g` and scanline `y` (`0 <= y < 20`), the little-endian word is at:

```text
offset = (g // 16) * 0x280 + y * 0x20 + (g % 16) * 2
word   = ROM[offset] | (ROM[offset + 1] << 8)
wide   = word & 0x03FF       # 10-pixel field, bits 0-9
narrow = word >> 10         # 6-pixel field, bits 10-15
```

Pixels are least-significant bit first, left to right. The standard font
generator uses records `0x000`-`0x0FF`, maps ASCII/Latin-1 and DEC special
graphics, and reserves `U+E000`-`U+E0FF` for the original ROM slots.

The additional outputs use these coherent bitmap regions:

| Output | ROM field | Space record | A record | Source scanlines | Row shift |
| --- | --- | ---: | ---: | ---: | ---: |
| `vt330-10x20-alternate.ttf` | 10-bit | `0x190` | `0x1B1` | 0-19 | 0 |
| `vt330-10x12-upper.ttf` | 10-bit | `0x1F0` | `0x211` | 0-11 | +5 |
| `vt330-10x7-lower.ttf` | 10-bit | `0x1F0` | `0x211` | 13-19 | -4 |
| `vt330-6x10-upper.ttf` | 6-bit | `0x190` | `0x1B1` | 0-9 | +7 |
| `vt330-6x9-lower.ttf` | 6-bit | `0x190` | `0x1B1` | 11-19 | -2 |

The row shifts align vertically stacked source forms for standalone font use;
they are not claims about how the terminal display controller addresses those
records. The dimensions in the filenames are the largest glyph bitmap in each
monospaced specimen.

## VT330/VT340 mode attribution

The standard outputs are directly associated with normal terminal text:

| Output | Mode use | Bitmap |
| --- | --- | --- |
| `vt330-80.ttf` | normal 80-column text | 10×20 |
| `vt330-132.ttf` | normal 132-column text | 6×20 |
| `vt330-10x20-alternate.ttf` | additional graphics text | 10×20 |
| `vt330-10x12-upper.ttf` | upper graphics source | 10×12 |
| `vt330-10x7-lower.ttf` | lower graphics source | 10×7 |
| `vt330-6x10-upper.ttf` | upper graphics source | 6×10 |
| `vt330-6x9-lower.ttf` | lower graphics source | 6×9 |

The graphics parsers use controller source rectangles rather than selecting
these TTF files by name. The firmware proves the following for the original
VT330/VT340 program set:

| Subsystem | Proven font/crop selection | Remaining physical mapping |
| --- | --- | --- |
| Tektronix 4010/4014 | 8×13 and 5×8/5×7 aligned crops; 8×20 and 5×10 enlarged crops | Mapping controller origins through the DC7051 VAD/ADD bus to E49 specimens |
| ReGIS | normal-text special case for size 0, or 8×20 cells from six 24-by-4 controller source windows | Mapping each descriptor through the VAD/ADD bus to E49 fields |
| line/point/vector graphics | no character font | not applicable |

Tektronix escape `9` shares the 8×13 raster crop with `8`, `1`, `2`, and `3`
but uses different spacing state. The five additional TTFs are direct,
standalone extractions of the identified ROM regions; the DC7051 still derives
its final 5- and 8-pixel-wide display crops through controller addressing, so
they are not asserted to be one-for-one selectable desktop fonts for a
Tektronix or ReGIS mode. See
[`vt340-reverse-engineering`](https://github.com/rbanffy/vt340-reverse-engineering),
especially `GRAPHICS-RENDERING.md`, for the current evidence and unresolved
controller-address transform.

## Verify

```sh
python3 -m unittest discover -s tests -v
```

The tests require `23-236E6.bin`, compare all generated pixels, mappings, and
horizontal metrics with the committed normal fonts, and check all additional
font extraction and input-safety behavior.

## Examples

<img width="867" height="610" alt="80-column VT-330 font example" src="https://github.com/user-attachments/assets/9077de40-fc0e-4f35-aa9f-2ea62c2d123e" />

<img width="854" height="587" alt="132-column VT-330 font example" src="https://github.com/user-attachments/assets/90eb282c-1b26-49e9-a6b0-a3656aa0eda0" />
