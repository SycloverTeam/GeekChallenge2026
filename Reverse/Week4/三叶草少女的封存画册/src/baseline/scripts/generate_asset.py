#!/usr/bin/env python3
"""Create the small flag image without requiring Pillow or ImageMagick."""

from __future__ import annotations

import binascii
import struct
import zlib
from pathlib import Path


FLAG = "SYC{p4k_unp4ck3r_m4st3r}"
SCALE = 4
MARGIN = 20

# A compact 5x7 bitmap font for every character used by the flag.
FONT = {
    "S": ("11111", "10000", "10000", "11111", "00001", "00001", "11111"),
    "Y": ("10001", "10001", "01010", "00100", "00100", "00100", "00100"),
    "C": ("01111", "10000", "10000", "10000", "10000", "10000", "01111"),
    "{": ("0011", "0100", "0100", "1000", "0100", "0100", "0011"),
    "}": ("1100", "0010", "0010", "0001", "0010", "0010", "1100"),
    "_": ("00000", "00000", "00000", "00000", "00000", "00000", "11111"),
    "p": ("00000", "11110", "10001", "11110", "10000", "10000", "10000"),
    "k": ("10000", "10000", "10010", "10100", "11000", "10100", "10010"),
    "u": ("00000", "10001", "10001", "10001", "10001", "10011", "01101"),
    "n": ("00000", "11110", "10001", "10001", "10001", "10001", "10001"),
    "c": ("00000", "01111", "10000", "10000", "10000", "10000", "01111"),
    "e": ("00000", "01110", "10001", "11111", "10000", "10001", "01110"),
    "r": ("00000", "10110", "11001", "10000", "10000", "10000", "10000"),
    "m": ("00000", "11011", "10101", "10101", "10101", "10101", "10101"),
    "a": ("00000", "00000", "01110", "00001", "01111", "10001", "01111"),
    "s": ("00000", "01111", "10000", "01110", "00001", "00001", "11110"),
    "t": ("00100", "00100", "11111", "00100", "00100", "00100", "00011"),
    "4": ("00010", "00110", "01010", "10010", "11111", "00010", "00010"),
    "3": ("11110", "00001", "00001", "01110", "00001", "00001", "11110"),
}


def chunk(kind: bytes, payload: bytes) -> bytes:
    return struct.pack(">I", len(payload)) + kind + payload + struct.pack(">I", binascii.crc32(kind + payload) & 0xFFFFFFFF)


def build_png() -> bytes:
    glyph_widths = [len(FONT[ch][0]) for ch in FLAG]
    width = MARGIN * 2 + sum((glyph + 1) * SCALE for glyph in glyph_widths)
    height = MARGIN * 2 + 7 * SCALE
    rows = bytearray()
    for y in range(height):
        rows.append(0)
        glyph_y = (y - MARGIN) // SCALE
        for x in range(width):
            ink = False
            cursor = MARGIN
            if 0 <= glyph_y < 7:
                for ch in FLAG:
                    glyph = FONT[ch]
                    glyph_width = len(glyph[0])
                    if cursor <= x < cursor + glyph_width * SCALE:
                        glyph_x = (x - cursor) // SCALE
                        ink = glyph[glyph_y][glyph_x] == "1"
                        break
                    cursor += (glyph_width + 1) * SCALE
            if ink:
                rows.extend((22, 62, 82))
            else:
                rows.extend((245, 248, 250))

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    # The metadata is useful to organizers after decrypting the image; it is
    # encrypted along with the pixels and therefore absent from the PE.
    text = b"Comment\0Pak Unpacker recovery artifact"
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"tEXt", text) + chunk(b"IDAT", zlib.compress(bytes(rows), 9)) + chunk(b"IEND", b"")


def main() -> None:
    output = Path(__file__).resolve().parents[1] / "assets" / "flag.png"
    output.write_bytes(build_png())
    print(f"wrote {output} ({output.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
