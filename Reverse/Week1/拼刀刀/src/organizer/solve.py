"""Independent solution: XOR invitation codes or patch the next registration serial."""
import argparse
import json
from pathlib import Path
import socket
import struct
import time


def code(serial):
    return f"KD-{serial ^ 0x13572468:08X}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("codes")
    tcp = commands.add_parser("redeem")
    tcp.add_argument("host")
    tcp.add_argument("port", type=int)
    patch = commands.add_parser("patch")
    patch.add_argument("save", type=Path)
    patch.add_argument("--next", type=int, required=True, dest="next_serial")
    args = parser.parse_args()
    if args.command == "patch":
        raw = bytearray(args.save.read_bytes())
        if len(raw) < 16 or raw[:4] != b"KDD3" or struct.unpack_from("<I", raw, 4)[0] != 3:
            parser.error("not a supported KDD3 save.dat")
        if not 1 <= args.next_serial <= 0x7FFFFFFF:
            parser.error("--next must be between 1 and 2147483647")
        backup = args.save.with_name(args.save.name + f".bak.{time.time_ns()}")
        with backup.open("xb") as stream:
            stream.write(raw)
        struct.pack_into("<I", raw, 12, args.next_serial - 1)
        args.save.write_bytes(raw)
        print(f"Next registration: {args.next_serial}; backup: {backup}")
        return
    request = {"op": "redeem", "lucky_code": code(6), "special_code": code(1000)}
    if args.command == "codes":
        print(json.dumps(request, separators=(",", ":")))
        return
    with socket.create_connection((args.host, args.port), timeout=10) as connection:
        connection.sendall(json.dumps(request).encode() + b"\n")
        with connection.makefile("rb") as stream:
            line = stream.readline(4097)
    if len(line) > 4096 or not line.endswith(b"\n"):
        raise SystemExit("Incomplete or oversized response")
    response = json.loads(line)
    if response.get("ok") is not True:
        raise SystemExit(f"Rejected: {response}")
    print(response["flag"])


if __name__ == "__main__":
    main()
