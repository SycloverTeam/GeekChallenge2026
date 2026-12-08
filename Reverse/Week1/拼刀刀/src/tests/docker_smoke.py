"""Exercise the local Week 1 Docker image without publishing it."""
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
IMAGE = "linye9999/syc-kandao:2.1"
TOKEN = "00000000-0000-4000-8000-000000000002"
FLAG = "SYC{" + TOKEN + "}"
NAME = "kandao-week1-qa-" + str(os.getpid())


def docker(*args, check=True):
    return subprocess.run(["wsl", "-d", "Ubuntu-24.04", "-u", "root", "--", "docker", *args],
                          capture_output=True, text=True, encoding="utf-8", check=check, timeout=45)


def exchange(port, request=None):
    if request is None:
        request = {"op": "redeem", "lucky_code": "KD-1357246E", "special_code": "KD-13572780"}
    with socket.create_connection(("127.0.0.1", port), timeout=5) as connection:
        connection.sendall(json.dumps(request).encode() + b"\n")
        with connection.makefile("rb") as stream:
            return json.loads(stream.readline(4097))


def ready(port):
    for _ in range(30):
        try:
            assert exchange(port) == {"ok": True, "flag": FLAG}
            return
        except (OSError, ValueError):
            time.sleep(0.1)
    raise AssertionError("Container did not return the injected flag")


def main():
    missing = docker("run", "--rm", IMAGE, check=False)
    assert missing.returncode != 0 and "Set FLAG" in missing.stderr
    created = False
    try:
        docker("run", "-d", "--name", NAME, "--read-only", "--cap-drop", "ALL",
               "--security-opt", "no-new-privileges:true", "--pids-limit", "96", "--memory", "128m",
               "-p", "127.0.0.1::8888", "-e", "SYC_FLAG=" + TOKEN, IMAGE)
        created = True
        state = json.loads(docker("inspect", NAME).stdout)[0]
        port = int(state["NetworkSettings"]["Ports"]["8888/tcp"][0]["HostPort"])
        assert state["Config"]["User"] == "65534:65534"
        assert state["HostConfig"]["ReadonlyRootfs"]
        assert "ALL" in state["HostConfig"]["CapDrop"]
        assert "SYC_FLAG=" + TOKEN in state["Config"]["Env"]
        ready(port)
        assert exchange(port, {"op": "ping"}) == {"ok": True}
        assert exchange(port, {"op": "redeem", "lucky_code": "KD-13572461", "special_code": "KD-13572780"}) == {"ok": False, "error": "NOT_ELIGIBLE"}
        assert exchange(port)["flag"] == FLAG
        assert docker("exec", NAME, "python", "-c", "import os; print(os.environ['SYC_FLAG'])").stdout.strip() == TOKEN
        with tempfile.TemporaryDirectory(prefix="kandao-docker-v3-") as directory:
            subprocess.run([sys.executable, str(ROOT / "tests" / "make_fixture.py"), directory,
                            "--phase", "ready"], check=True, capture_output=True)
            run = subprocess.run([str(ROOT / "dist" / "week1" / "player" / "KanYiDao.exe"),
                                  "--data-dir", directory],
                                 input=f"127.0.0.1:{port}\n2\n主账号\n1234\n3\n0\n".encode(),
                                 capture_output=True, check=True, timeout=15)
            assert FLAG.encode() in run.stdout
        docker("restart", NAME)
        state = json.loads(docker("inspect", NAME).stdout)[0]
        port = int(state["NetworkSettings"]["Ports"]["8888/tcp"][0]["HostPort"])
        ready(port)
        print("PASS: Docker image, injected UUID flag, replay/restart, non-root/read-only, packaged Windows client")
    finally:
        if created:
            docker("rm", "-f", NAME)


if __name__ == "__main__":
    main()
