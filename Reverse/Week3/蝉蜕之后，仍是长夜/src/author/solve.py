#!/usr/bin/env python3
"""Author-side regression solver that reproduces the runtime repair offline."""

import argparse
import json
import struct
import subprocess
import sys
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from des_reference import decrypt_ecb


VAULT_RVA = 0x5020
VAULT_HEADER_SIZE = 24
FAULT_STATE = 0xC17F3A29
FAULT_MUL = 0x3D
FAULT_ADD = 0xA7


def u32(value: int) -> int:
    return value & 0xFFFFFFFF


def xorshift32(state: int) -> int:
    state ^= u32(state << 13)
    state ^= state >> 17
    state ^= u32(state << 5)
    return u32(state)


def repair_ciphertext(ciphertext: bytearray) -> None:
    state = FAULT_STATE
    for index in range(len(ciphertext)):
        state = (state * FAULT_MUL + FAULT_ADD) & 0xFFFFFFFF
        ciphertext[index] ^= (state & 0xFF) | 1


def recover_flag(stage: bytes) -> bytes:
    key = b"GEEK2026"
    for offset in range(len(stage) - 32 + 1):
        candidate = decrypt_ecb(stage[offset:offset + 32], key)
        if candidate.endswith(b"\x04" * 4):
            flag = candidate[:-4]
            if flag.startswith(b"SYC{") and flag.endswith(b"}"):
                return flag
    raise SystemExit("flag-check table recovery failed")


def derive_seed(nonce: int, stage_key: int) -> int:
    seed = u32((0x6D5A56DA ^ 0xA5C31F27) + (0x10293847 ^ 0x5F16C7B9)) ^ nonce
    seed ^= u32(stage_key * 0x045D9F3B)
    seed ^= ((stage_key << 16) | stage_key) & 0xFFFFFFFF
    return u32((seed << 7) | (seed >> 25))


def decrypt(ciphertext: bytes, nonce: int, stage_key: int, limit=None) -> bytes:
    state = derive_seed(nonce, stage_key)
    output_size = len(ciphertext) if limit is None else min(limit, len(ciphertext))
    output = bytearray(output_size)
    for i in range(output_size):
        value = ciphertext[i]
        if (i & 3) == 0:
            state = xorshift32(state)
        key = (state >> ((i & 3) * 8)) & 0xFF
        output[i] = value ^ key ^ ((i * 0x3D + 0x17) & 0xFF)
    return bytes(output)


def derive_stage_key(data: bytes) -> int:
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    machine, sections = struct.unpack_from("<HH", data, e_lfanew + 4)
    optional = e_lfanew + 24
    entry = struct.unpack_from("<I", data, optional + 16)[0]
    image_size = struct.unpack_from("<I", data, optional + 56)[0]
    header_size = struct.unpack_from("<I", data, optional + 60)[0]
    mix = ((e_lfanew & 0xFFFF) << 16) ^ (machine << 8) ^ sections
    mix ^= image_size ^ (header_size << 1) ^ (entry * 3) ^ 0x0081B20B
    return (mix ^ (mix >> 16)) & 0xFFFF


def unpack_with_upx(source: Path, destination: Path, upx: str) -> None:
    destination.write_bytes(source.read_bytes())
    subprocess.run([upx, "-d", "--force", str(destination)], check=True,
                   stdout=subprocess.DEVNULL)


def rva_to_file_offset(data: bytes, rva: int) -> int:
    pe_offset = struct.unpack_from("<I", data, 0x3C)[0]
    sections = struct.unpack_from("<H", data, pe_offset + 6)[0]
    optional_size = struct.unpack_from("<H", data, pe_offset + 20)[0]
    section_offset = pe_offset + 24 + optional_size
    for index in range(sections):
        current = section_offset + index * 40
        virtual_size, virtual_address, raw_size, raw_offset = struct.unpack_from(
            "<IIII", data, current + 8
        )
        span = max(virtual_size, raw_size)
        if virtual_address <= rva < virtual_address + span:
            offset = raw_offset + (rva - virtual_address)
            if offset < len(data):
                return offset
    raise SystemExit("fixed vault RVA is not present in the unpacked PE")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("challenge", type=Path)
    parser.add_argument("--upx", default="upx")
    parser.add_argument("--output", type=Path, default=Path("recovered-stage.dll"))
    args = parser.parse_args()

    unpacked = args.output.parent / ".faultline-solve-outer.exe"
    try:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        unpack_with_upx(args.challenge, unpacked, args.upx)
        data = unpacked.read_bytes()
    finally:
        unpacked.unlink(missing_ok=True)

    offset = rva_to_file_offset(data, VAULT_RVA)
    size, nonce, plain_crc, _, _, _ = struct.unpack_from("<6I", data, offset)
    begin = offset + VAULT_HEADER_SIZE
    ciphertext = bytearray(data[begin:begin + size])
    if len(ciphertext) != size:
        raise SystemExit("truncated encrypted stage")
    damaged_crc = zlib.crc32(ciphertext) & 0xFFFFFFFF
    repair_ciphertext(ciphertext)
    plain = None
    found_key = None
    for stage_key in range(0x10000):
        candidate = decrypt(ciphertext, nonce, stage_key, 0x100)
        if not candidate.startswith(b"MZ"):
            continue
        e_lfanew = struct.unpack_from("<I", candidate, 0x3C)[0]
        if e_lfanew + 0x5C > len(candidate) or candidate[e_lfanew:e_lfanew + 4] != b"PE\0\0":
            continue
        if struct.unpack_from("<H", candidate, e_lfanew + 24)[0] != 0x10B:
            continue
        full_candidate = decrypt(ciphertext, nonce, stage_key)
        if (zlib.crc32(full_candidate) & 0xFFFFFFFF == plain_crc
                and derive_stage_key(full_candidate) == stage_key):
            plain = full_candidate
            found_key = stage_key
            break
    if plain is None:
        raise SystemExit("stage recovery failed")
    args.output.write_bytes(plain)

    manifest = {
        "payload_file_offset": offset,
        "damaged_cipher_crc32": f"{damaged_crc:08x}",
        "repair_mode": "whole_ciphertext_lcg_xor",
        "repaired_byte_count": len(ciphertext),
        "stage_size": len(plain),
        "stage_crc32": f"{plain_crc:08x}",
    }
    print(json.dumps(manifest, indent=2))
    print(f"stage-key: {found_key:04x}")
    print(recover_flag(plain).decode("ascii"))


if __name__ == "__main__":
    main()
