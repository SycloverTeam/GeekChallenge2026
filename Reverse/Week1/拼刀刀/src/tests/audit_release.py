"""Audit player/server package separation and print reproducible file hashes."""
import hashlib
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parents[1]
DIST = ROOT / "dist" / "week1"


def main():
    player = DIST / "拼刀刀_选手附件.zip"
    with zipfile.ZipFile(player) as archive:
        names = set(archive.namelist())
        if names != {"player/KanYiDao.exe", "player/README.txt"}:
            raise AssertionError(f"Unexpected player package files: {names}")
        binary = archive.read("player/KanYiDao.exe")
        if binary != (DIST / "player" / "KanYiDao.exe").read_bytes():
            raise AssertionError("Packaged executable is stale")
        if binary[:2] != b"MZ" or b"flag{" in binary or b"LOCAL_TEST_ONLY" in binary:
            raise AssertionError("Invalid executable or embedded flag")
    with zipfile.ZipFile(DIST / "拼刀刀_服务端.zip") as archive:
        names = set(archive.namelist())
        if not {"server/Dockerfile", "server/server.py", "server/.dockerignore"} <= names:
            raise AssertionError("Incomplete Docker deployment package")
        for name in ("server/Dockerfile", "server/server.py", "server/protocol.py", "docs/DEPLOY.md"):
            if archive.read(name) != (ROOT / name).read_bytes():
                raise AssertionError(f"Deployment package is stale: {name}")
        if any("__pycache__" in n or n.endswith(".pyc") or n.endswith(".env") for n in names):
            raise AssertionError("Unexpected deployment state or cache")
    print("PASS: player package has only executable + player instructions; deployment package is clean")
    for path in sorted(DIST.glob("*.zip")):
        print(path.name, path.stat().st_size, hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    main()
