"""Create a fixed-record save in an isolated organizer test directory."""
import argparse
from pathlib import Path
import struct
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "server"))
from protocol import encode_invite

RECORD = struct.Struct("<I49s13s12sIII12s12s")


def fixture(phase):
    output = bytearray(b"KDD3" + struct.pack("<III", 3, 3, 1000))
    for i, (serial, name) in enumerate(((1, "主账号"), (6, "好友小六"), (1000, "好友小千"))):
        active = phase if i == 0 else 1
        output += RECORD.pack(serial, name.encode(), b"1234", encode_invite(serial).encode(),
                              active, 9999 if active == 1 else 0, 0 if active >= 4 else 1000,
                              encode_invite(6).encode() if active >= 2 else b"",
                              encode_invite(1000).encode() if active >= 4 else b"")
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--phase", choices=("claim", "awarded", "verify", "ready"), default="claim")
    args = parser.parse_args()
    target = args.directory / "save.dat"
    target.parent.mkdir(parents=True, exist_ok=True)
    phase = {"claim": 1, "awarded": 2, "verify": 3, "ready": 4}[args.phase]
    with target.open("xb") as stream:
        stream.write(fixture(phase))
    print(target)


if __name__ == "__main__":
    main()
