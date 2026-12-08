#!/usr/bin/env python3
from __future__ import annotations

import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "package"
EXPECTED = {"fdijkstra", "README.txt"}


def main() -> None:
    entries = {path.name for path in PACKAGE.iterdir()}
    if entries != EXPECTED:
        raise SystemExit(
            f"unsafe package contents: expected {sorted(EXPECTED)}, got {sorted(entries)}"
        )

    binary = PACKAGE / "fdijkstra"
    output = subprocess.run(
        ["strings", "-a", str(binary)],
        text=True,
        capture_output=True,
        check=True,
    ).stdout.lower()
    if "syc{" in output:
        raise SystemExit("plaintext flag leaked into package/fdijkstra")

    print("package contains only fdijkstra and README.txt; no plaintext flag found")


if __name__ == "__main__":
    main()
