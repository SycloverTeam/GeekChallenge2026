#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import struct
import zipfile
from pathlib import Path


PROFILE_HEADER = struct.Struct("<4sBHBBBBI")
SPANS_HEADER = struct.Struct("<4sBH")
SPAN_RECORD = struct.Struct("<HHHHHH")


def read_uleb128(handle) -> int:
    value = 0
    shift = 0
    while True:
        raw = handle.read(1)
        if not raw:
            raise EOFError("truncated ULEB128")
        byte = raw[0]
        value |= (byte & 0x7F) << shift
        if not byte & 0x80:
            return value
        shift += 7
        if shift > 28:
            raise ValueError("ULEB128 value is too large")


def inspect_instance(path: Path) -> None:
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        print(json.dumps(manifest, indent=2))

        with archive.open("profile.tcap") as profile:
            header = PROFILE_HEADER.unpack(profile.read(PROFILE_HEADER.size))
            print("profile header:", header)

        with archive.open("spans.bin") as spans:
            header = SPANS_HEADER.unpack(spans.read(SPANS_HEADER.size))
            print("spans header:", header)


def read_profile(path: Path):
    # The file layout is documented in audit_notes.md. Implement record parsing,
    # token-position accumulation, and weight normalization here.
    raise NotImplementedError


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("instance", type=Path)
    args = parser.parse_args()
    inspect_instance(args.instance)


if __name__ == "__main__":
    main()

