#!/usr/bin/env python3
"""Release smoke test for the Pak Encryptor player binary."""

from __future__ import annotations

import argparse
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from custom_aes import decrypt_ecb_pkcs7


KEY = "840696A89596F4442A540069686753219CB1498BD2FC372585853D7428B11EBA"
TEST_PLAINTEXT = bytes(range(1, 64)) + b"\x00pak-encryptor-smoke\xff"


def verify_pe(binary: bytes) -> None:
    if binary[:2] != b"MZ":
        raise AssertionError("output is not a PE file")
    pe_offset = struct.unpack_from("<I", binary, 0x3C)[0]
    if binary[pe_offset : pe_offset + 4] != b"PE\0\0":
        raise AssertionError("PE signature is missing")
    if struct.unpack_from("<H", binary, pe_offset + 4)[0] != 0x8664:
        raise AssertionError("expected AMD64 machine type")
    if b"PakUnpacker_KeyReady\0" not in binary:
        raise AssertionError("dynamic-analysis export is missing")
    if b"PakUnpacker_Recover\0" in binary:
        raise AssertionError("deprecated recovery export is still present")


def main() -> None:
    default = Path(__file__).resolve().parents[1] / "build" / "PakUnpacker.exe"
    parser = argparse.ArgumentParser()
    parser.add_argument("executable", nargs="?", type=Path, default=default)
    args = parser.parse_args()
    executable = args.executable.resolve()
    binary = executable.read_bytes()
    verify_pe(binary)
    temp_dir = Path(tempfile.mkdtemp(prefix="pak_encryptor_verify_", dir=executable.parent))
    try:
        source = temp_dir / "plain.bin"
        encrypted = temp_dir / "plain.bin.pak"
        source.write_bytes(TEST_PLAINTEXT)
        completed = subprocess.run(
            [str(executable), "--encrypt", str(source), str(encrypted)],
            input=KEY + "\n", text=True,
            capture_output=True, cwd=executable.parent, timeout=10,
        )
        transcript = completed.stdout + completed.stderr
        if completed.returncode != 0 or "Encryption successful!" not in transcript:
            raise AssertionError(f"normal run failed:\n{transcript}")
        recovered = decrypt_ecb_pkcs7(encrypted.read_bytes(), bytes.fromhex(KEY))
        if recovered != TEST_PLAINTEXT:
            raise AssertionError("offline AES round-trip mismatch")
        print(transcript.strip())
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)
    print(f"[ok] verified {executable} ({len(binary)} bytes)")


if __name__ == "__main__":
    main()
