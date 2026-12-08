#!/usr/bin/env python3
"""Organizer-side offline solve once the 32-byte key is recovered."""

from __future__ import annotations

import argparse
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from custom_aes import decrypt_ecb_pkcs7


KEY = bytes.fromhex("840696A89596F4442A540069686753219CB1498BD2FC372585853D7428B11EBA")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("pak", type=Path, help="dumped flag.png.pak ciphertext")
    parser.add_argument("output", type=Path, nargs="?", default=Path("offline_flag.png"))
    args = parser.parse_args()
    plaintext = decrypt_ecb_pkcs7(args.pak.read_bytes(), KEY)
    args.output.write_bytes(plaintext)
    print(f"wrote {args.output} ({len(plaintext)} bytes)")


if __name__ == "__main__":
    main()
