#!/usr/bin/env python3
"""Extract the E49's composite 16x20 glyphs into labeled SVG atlases."""

import argparse
from html import escape
from pathlib import Path


ROWS = 20
GLYPH_WIDTH = 16
GLYPHS_PER_BANK = 16
BANK_BYTES = 640
GLYPH_RECORDS = 592
ROM_SIZE = 32768
PIXEL = 8
LABEL_WIDTH = 72
HEADER_HEIGHT = 34
PADDING = 8
ROWS_PER_ATLAS = 8
BLOCK_GAP = 8


def scanline_address(record, row):
    """Return the physical byte address of one packed scanline."""
    return (record // GLYPHS_PER_BANK) * BANK_BYTES + row * 32 + (record % GLYPHS_PER_BANK) * 2


def composite_glyph(rom, record):
    """Return twenty packed 16-bit rows for a paired ROM glyph."""
    return [
        int.from_bytes(rom[address:address + 2], "little")
        for address in (scanline_address(record, row) for row in range(ROWS))
    ]


def atlas_svg(rom, page):
    """Render eight vertically separated glyph rows as an SVG atlas."""
    first_record = page * GLYPHS_PER_BANK * ROWS_PER_ATLAS
    records = min(GLYPHS_PER_BANK * ROWS_PER_ATLAS, GLYPH_RECORDS - first_record)
    glyph_rows = (records + GLYPHS_PER_BANK - 1) // GLYPHS_PER_BANK
    glyph_width = GLYPH_WIDTH * PIXEL
    glyph_height = ROWS * PIXEL
    block_height = glyph_height + HEADER_HEIGHT
    width = LABEL_WIDTH + GLYPHS_PER_BANK * glyph_width + PADDING * 2
    height = glyph_rows * block_height + max(0, glyph_rows - 1) * BLOCK_GAP + 42
    title = f"E49 glyph records {first_record:03X}-{first_record + records - 1:03X}"
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title desc">',
        f'  <title id="title">{escape(title)}</title>',
        '  <desc id="desc">Composite 16 by 20 glyphs. The first 10 pixels are the '
        'wide-field bits and the last 6 pixels are the narrow-field bits. Each row '
        'is labeled with its physical ROM byte address.</desc>',
        "  <style>",
        "    text { font-family: monospace; fill: #202020; }",
        "    .address { font-size: 8px; text-anchor: end; }",
        "    .record { font-size: 9px; text-anchor: middle; font-weight: bold; }",
        "  </style>",
        f'  <rect width="{width}" height="{height}" fill="#fff"/>',
    ]

    for block in range(glyph_rows):
        block_record = first_record + block * GLYPHS_PER_BANK
        block_records = min(GLYPHS_PER_BANK, records - block * GLYPHS_PER_BANK)
        block_y = block * (block_height + BLOCK_GAP)
        glyph_y = block_y + HEADER_HEIGHT

        for column in range(block_records):
            x = PADDING + LABEL_WIDTH + column * glyph_width + glyph_width // 2
            parts.append(
                f'  <text class="record" x="{x}" y="{block_y + HEADER_HEIGHT - 10}">'
                f'{block_record + column:03X}</text>'
            )

        for row in range(ROWS):
            address = scanline_address(block_record, row)
            y = glyph_y + row * PIXEL
            parts.append(
                f'  <text class="address" x="{PADDING + LABEL_WIDTH - 6}" '
                f'y="{y + PIXEL - 1}">0x{address:04X}</text>'
            )
            parts.append(
                f'  <text class="address" x="{width - PADDING}" '
                f'y="{y + PIXEL - 1}">'
                f'0x{address + (block_records - 1) * 2:04X}</text>'
            )

        for column in range(block_records):
            rows = composite_glyph(rom, block_record + column)
            origin_x = PADDING + LABEL_WIDTH + column * glyph_width
            for row, bits in enumerate(rows):
                for pixel in range(GLYPH_WIDTH):
                    if bits & (1 << pixel):
                        x = origin_x + pixel * PIXEL
                        y = glyph_y + row * PIXEL
                        fill = "#111" if pixel < 10 else "#365"
                        parts.append(
                            f'  <rect x="{x}" y="{y}" width="{PIXEL}" '
                            f'height="{PIXEL}" fill="{fill}"/>'
                        )
            parts.append(
                f'  <rect x="{origin_x}" y="{glyph_y}" width="{glyph_width}" '
                f'height="{glyph_height}" fill="none" stroke="#777" stroke-width="0.5"/>'
            )
            divider_x = origin_x + 10 * PIXEL
            parts.append(
                f'  <line x1="{divider_x}" y1="{glyph_y}" x2="{divider_x}" '
                f'y2="{glyph_y + glyph_height}" stroke="#aaa" stroke-width="0.5"/>'
            )

    parts.extend([
        f'  <text class="record" x="{width // 2}" y="{height - 10}">'
        f'{escape(title)} (wide 10 + narrow 6)</text>',
        "</svg>",
        "",
    ])
    return "\n".join(parts)


def output_paths(rom_path, output_dir):
    stem = rom_path.stem
    records_per_page = GLYPHS_PER_BANK * ROWS_PER_ATLAS
    count = (GLYPH_RECORDS + records_per_page - 1) // records_per_page
    return [
        output_dir / f"{stem}-glyph-atlas-{page:02d}.svg"
        for page in range(count)
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("roms", nargs="+", type=Path,
                        help="one or more 32 KiB E49 character ROM images")
    parser.add_argument("-o", "--output-dir", type=Path, required=True,
                        help="existing output directory; existing SVGs are not overwritten")
    args = parser.parse_args()

    if not args.output_dir.is_dir():
        parser.error(f"output directory does not exist: {args.output_dir}")

    jobs = []
    all_paths = set()
    for rom_path in args.roms:
        try:
            rom = rom_path.read_bytes()
        except OSError as error:
            parser.error(f"cannot read {rom_path}: {error}")
        if len(rom) != ROM_SIZE:
            parser.error(f"{rom_path}: expected a {ROM_SIZE}-byte ROM, got {len(rom)} bytes")
        paths = output_paths(rom_path, args.output_dir)
        if any(path in all_paths for path in paths):
            parser.error(f"input filenames produce the same output names: {rom_path.name}")
        for path in paths:
            if path.exists():
                parser.error(f"refusing to overwrite {path}")
        all_paths.update(paths)
        jobs.append((rom_path, rom, paths))

    for rom_path, rom, paths in jobs:
        for page, path in enumerate(paths):
            path.write_text(atlas_svg(rom, page), encoding="utf-8")
        print(f"Wrote {len(paths)} atlas SVGs for {rom_path}")


if __name__ == "__main__":
    main()
