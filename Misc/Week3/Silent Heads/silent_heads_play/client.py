#!/usr/bin/env python3
from __future__ import annotations

import argparse
from pathlib import Path

import requests


def headers(token: str | None) -> dict[str, str]:
    return {"X-Team-Token": token} if token else {}


def download(url: str, token: str | None, output: Path) -> None:
    response = requests.get(
        f"{url.rstrip('/')}/api/instance",
        headers=headers(token),
        timeout=120,
    )
    response.raise_for_status()
    output.write_bytes(response.content)
    print(f"saved {len(response.content)} bytes to {output}")


def verify(url: str, token: str | None, proof: str) -> None:
    response = requests.post(
        f"{url.rstrip('/')}/api/verify",
        headers=headers(token),
        json={"proof": proof},
        timeout=30,
    )
    response.raise_for_status()
    print(response.json())


def main() -> None:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command", required=True)

    download_parser = subparsers.add_parser("download")
    download_parser.add_argument("--url", required=True)
    download_parser.add_argument("--token")
    download_parser.add_argument("--output", type=Path, default=Path("instance.zip"))

    verify_parser = subparsers.add_parser("verify")
    verify_parser.add_argument("--url", required=True)
    verify_parser.add_argument("--token")
    verify_parser.add_argument("--proof", required=True)

    args = parser.parse_args()
    if args.command == "download":
        download(args.url, args.token, args.output)
    else:
        verify(args.url, args.token, args.proof)


if __name__ == "__main__":
    main()

