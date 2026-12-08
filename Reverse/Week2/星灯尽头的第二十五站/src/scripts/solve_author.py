#!/usr/bin/env python3
from __future__ import annotations

import hashlib
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = ROOT / "generator" / "graph_private.json"


def serialize(graph: list[list[dict[str, int]]], path: list[int]) -> bytes:
    data = bytearray(b"FDG2")
    data.append(len(path) - 1)
    total_cost = 0
    for src, dst in zip(path, path[1:]):
        weight = next(edge["weight"] for edge in graph[src] if edge["to"] == dst)
        data += struct.pack("<BBH", src, dst, weight)
        total_cost += weight
    data += struct.pack("<I", total_cost)
    return bytes(data)


def main() -> None:
    challenge = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    path = challenge["shortest_path"]
    serialized = serialize(challenge["graph"], path)
    digest = hashlib.sha256(serialized).digest()
    ciphertext = bytes.fromhex(challenge["ciphertext_hex"])
    plaintext = bytes(value ^ digest[index] for index, value in enumerate(ciphertext))

    print("path:", " -> ".join(map(str, path)))
    print("input:")
    print("\n".join(map(str, path[1:])))
    print("flag:", plaintext.decode("ascii"))


if __name__ == "__main__":
    main()
