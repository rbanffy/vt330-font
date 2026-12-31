#!/usr/bin/env python3
"""Reconstruct the VT330 TrueType fonts from the character ROM."""

import argparse
from pathlib import Path

from fontTools.fontBuilder import FontBuilder
from fontTools.pens.ttGlyphPen import TTGlyphPen


PIXEL = 50
ROWS = 20
ROM_SIZE = 32768
SPECIAL = {
    0x25C6: 0x01, 0x2592: 0x02, 0x2409: 0x03, 0x240C: 0x04,
    0x240D: 0x05, 0x240A: 0x06, 0x2424: 0x09, 0x240B: 0x0A,
    0x2518: 0x0B, 0x2510: 0x0C, 0x250C: 0x0D, 0x2514: 0x0E,
    0x253C: 0x0F, 0x23BA: 0x10, 0x23BB: 0x11, 0x2500: 0x12,
    0x23BC: 0x13, 0x23BD: 0x14, 0x251C: 0x15, 0x2524: 0x16,
    0x2534: 0x17, 0x252C: 0x18, 0x2502: 0x19, 0x2264: 0x1A,
    0x2265: 0x1B, 0x03C0: 0x1C, 0x2260: 0x1D, 0x2421: 0x7F,
}
EXPERIMENTAL = (
    # filename suffix, family, width, record for ASCII space, source rows, row shift
    ("10x20-alternate", "10x20 Alternate", 10, 0x190, range(20), 0),
    ("10x12-upper", "10x12 Upper", 10, 0x1F0, range(12), 5),
    ("10x7-lower", "10x7 Lower", 10, 0x1F0, range(13, 20), -4),
    ("6x10-upper", "6x10 Upper", 6, 0x190, range(10), 7),
    ("6x9-lower", "6x9 Lower", 6, 0x190, range(11, 20), -2),
)


def rom_pixels(rom, slot, width):
    """Return lit pixel coordinates, with the origin at the cell's top left."""
    pixels = set()
    for y in range(ROWS):
        offset = (slot // 16) * 640 + y * 32 + (slot % 16) * 2
        word = int.from_bytes(rom[offset:offset + 2], "little")
        row = word if width == 10 else word >> 10
        pixels.update((x, y) for x in range(width) if row & (1 << x))
    return pixels


def outline(pixels):
    """Trace pixel boundaries, keeping diagonal-only neighbors separate."""
    edges = set()
    for x, y in pixels:
        # Clockwise in font coordinates; neighboring pixels cancel shared edges.
        corners = ((x, -y), (x + 1, -y), (x + 1, -y - 1), (x, -y - 1))
        for start, end in zip(corners, corners[1:] + corners[:1]):
            if (end, start) in edges:
                edges.remove((end, start))
            else:
                edges.add((start, end))

    outgoing = {}
    for start, end in edges:
        outgoing.setdefault(start, set()).add(end)

    pen = TTGlyphPen(None)
    while edges:
        start, end = min(edges)
        contour = [start]
        while True:
            edges.remove((start, end))
            outgoing[start].remove(end)
            if end == contour[0]:
                break
            contour.append(end)
            dx, dy = end[0] - start[0], end[1] - start[1]

            def turn(candidate):
                ex, ey = candidate[0] - end[0], candidate[1] - end[1]
                cross = dx * ey - dy * ex
                dot = dx * ex + dy * ey
                return {-1: 0, 0: 1 if dot > 0 else 3, 1: 2}[cross]

            start, end = end, min(outgoing[end], key=turn)

        pen.moveTo((contour[0][0] * PIXEL, contour[0][1] * PIXEL + 750))
        for x, y in contour[1:]:
            pen.lineTo((x * PIXEL, y * PIXEL + 750))
        pen.closePath()
    return pen.glyph()


def build_font(width, glyphs, cmap, family, postscript, description):
    box = {(x, y) for x in range(2, width) for y in range(3, 17)
           if x in (2, width - 1) or y in (3, 16)}
    glyphs[".notdef"] = outline(box)

    builder = FontBuilder(1000, isTTF=True)
    builder.setupGlyphOrder([".notdef"] + [name for name in glyphs if name != ".notdef"])
    builder.setupCharacterMap(cmap)
    builder.setupGlyf(glyphs)
    builder.setupHorizontalMetrics({
        name: (width * PIXEL, getattr(glyph, "xMin", 0))
        for name, glyph in glyphs.items()
    })
    builder.setupHorizontalHeader(ascent=750, descent=-250, lineGap=0)
    builder.setupNameTable({
        "familyName": family,
        "styleName": "Regular",
        "uniqueFontIdentifier": f"{postscript}-Pixel-1.001",
        "fullName": f"{family} Regular",
        "version": "Version 1.001",
        "psName": postscript,
        "description": description,
    })
    builder.setupOS2(
        version=3, fsType=2, sTypoAscender=750, sTypoDescender=-250,
        sTypoLineGap=0, usWinAscent=750, usWinDescent=250,
        sxHeight=400, sCapHeight=550 if width == 10 else 450,
    )
    builder.setupPost(isFixedPitch=1, underlinePosition=-50, underlineThickness=50)
    builder.setupMaxp()
    builder.font["head"].created = 2082844800
    builder.font["head"].modified = 2082844800
    builder.font.recalcTimestamp = False
    return builder.font


def make_font(rom, columns):
    width = 10 if columns == 80 else 6
    glyphs = {
        f"rom{slot:02X}": outline(rom_pixels(rom, slot, width))
        for slot in range(256)
    }
    cmap = {code: f"rom{code:02X}" for code in range(0x20, 0x7F)}
    cmap.update({code: f"rom{code:02X}" for code in range(0xA1, 0x100)})
    cmap[0xA0] = "rom20"
    cmap.update({code: f"rom{slot:02X}" for code, slot in SPECIAL.items()})
    cmap.update({0xE000 + slot: f"rom{slot:02X}" for slot in range(256)})
    return build_font(
        width, glyphs, cmap, f"VT330 {columns}", f"VT330-{columns}",
        f"Pixel outlines of the {width}x20 DEC ROM glyphs. Unicode ASCII, "
        "Latin-1, DEC Special Graphics and DELETE picture. U+E000-U+E0FF "
        "preserve all original ROM slots 00-FF.",
    )


def make_experimental_font(rom, suffix, family, width, base, rows, shift):
    glyphs = {}
    cmap = {}
    for code in range(0x20, 0x7F):
        slot = base + code - 0x20
        name = f"rom{slot:03X}"
        pixels = {(x, y + shift) for x, y in rom_pixels(rom, slot, width)
                  if y in rows}
        glyphs[name] = outline(pixels)
        cmap[code] = name
    return build_font(
        width, glyphs, cmap, f"VT330 Experimental {family}",
        f"VT330-Experimental-{suffix}",
        f"Experimental monospaced {width}x{len(rows)} ASCII-like glyphs from DEC ROM records "
        f"{base:03X}-{base + 0x5E:03X}. Repertoire and original use unverified.",
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("rom", type=Path, help="32 KiB E49 character ROM image")
    parser.add_argument("-o", "--output-dir", type=Path, required=True,
                        help="existing output directory; existing fonts are not overwritten")
    parser.add_argument("--experimental", action="store_true",
                        help="also generate experimental fonts from additional ROM records")
    args = parser.parse_args()

    rom = args.rom.read_bytes()
    if len(rom) != ROM_SIZE:
        parser.error(f"expected a {ROM_SIZE}-byte ROM, got {len(rom)} bytes")
    if not args.output_dir.is_dir():
        parser.error(f"output directory does not exist: {args.output_dir}")
    filenames = [f"vt330-{columns}.ttf" for columns in (80, 132)]
    if args.experimental:
        filenames.extend(f"vt330-experimental-{spec[0]}.ttf" for spec in EXPERIMENTAL)
    paths = [args.output_dir / name for name in filenames]
    for path in paths:
        if path.exists():
            parser.error(f"refusing to overwrite {path}")
    for columns, path in zip((80, 132), paths[:2]):
        make_font(rom, columns).save(path)
        print(f"Wrote {path}")
    for spec, path in zip(EXPERIMENTAL, paths[2:]):
        make_experimental_font(rom, *spec).save(path)
        print(f"Wrote {path}")


if __name__ == "__main__":
    main()
