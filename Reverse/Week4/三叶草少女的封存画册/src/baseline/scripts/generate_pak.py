#!/usr/bin/env python3
"""Encrypt assets/flag.png and emit a C++ byte-array translation unit."""

from __future__ import annotations

import hashlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from custom_aes import encrypt_ecb_pkcs7


KEY = bytes.fromhex("840696A89596F4442A540069686753219CB1498BD2FC372585853D7428B11EBA")


def format_bytes(data: bytes, width: int = 16) -> str:
    lines = []
    for offset in range(0, len(data), width):
        row = data[offset : offset + width]
        lines.append("    " + ", ".join(f"0x{value:02x}" for value in row) + ",")
    return "\n".join(lines)


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    asset = root / "assets" / "flag.png"
    data = asset.read_bytes()
    encrypted = encrypt_ecb_pkcs7(data, KEY)
    digest = hashlib.sha1(data).digest()
    (root / "assets" / "flag.png.pak").write_bytes(encrypted)
    source = f'''#include "pak_data.h"\n\nconst std::uint8_t kPakCiphertext[] = {{\n{format_bytes(encrypted)}\n}};\nconst std::size_t kPakCiphertextSize = sizeof(kPakCiphertext);\nconst std::uint8_t kExpectedSha1[20] = {{\n{format_bytes(digest, 20)}\n}};\n'''
    (root / "src" / "pak_data.cpp").write_text(source, encoding="ascii")
    print(f"asset={asset} ({len(data)} bytes)")
    print(f"ciphertext={len(encrypted)} bytes")
    print(f"pak={root / 'assets' / 'flag.png.pak'}")
    print(f"sha1={digest.hex()}")


if __name__ == "__main__":
    main()
