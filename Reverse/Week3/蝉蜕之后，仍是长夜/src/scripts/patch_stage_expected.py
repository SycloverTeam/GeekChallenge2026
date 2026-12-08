#!/usr/bin/env python3
import argparse
from pathlib import Path

from des_reference import encrypt_ecb


FLAG = b"SYC{UPX_St4g3_F4ult_L1n3_32}"
DES_KEY = b"GEEK2026"
FLAG_LENGTH = 28
CIPHER_LENGTH = 32


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("source", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()

    if len(FLAG) != FLAG_LENGTH:
        raise SystemExit("FLAG_LENGTH and author flag disagree")
    padding = CIPHER_LENGTH - len(FLAG)
    expected = encrypt_ecb(FLAG + bytes([padding]) * padding, DES_KEY)

    source = args.source.read_text(encoding="ascii")
    begin = source.index("    static const uint8_t expected[CIPHER_LENGTH] = {")
    body_begin = source.index("{", begin) + 1
    body_end = source.index("    };", body_begin)
    rows = []
    for offset in range(0, len(expected), 8):
        rows.append("        " + ", ".join(
            f"0x{x:02x}" for x in expected[offset:offset + 8]
        ) + ",")
    patched = source[:body_begin] + "\n" + "\n".join(rows) + "\n" + source[body_end:]
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(patched, encoding="ascii", newline="\n")


if __name__ == "__main__":
    main()
