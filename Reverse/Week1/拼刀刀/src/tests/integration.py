"""Run the compiled native client core and independent solution against real TCP."""
import os
import json
import struct
from pathlib import Path
import subprocess
import socketserver
import sys
import tempfile
import threading

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "server"))
from protocol import encode_invite
from server import Handler, Server

FLAG = "flag{ju5t_0n3_m0r3_n3w_u53r_LOCAL_TEST_ONLY}"


def main():
    checks = ROOT / "build" / "week1" / "client_checks.exe"
    if not checks.is_file():
        raise SystemExit("Run build.ps1 first")
    with Server(("127.0.0.1", 0), Handler) as server:
        server.flag = FLAG
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        port = server.server_address[1]
        try:
            for endpoint in (f"127.0.0.1:{port}", f"nc 127.0.0.1 {port}"):
                native = subprocess.run([str(checks), endpoint], check=True, capture_output=True)
                output = native.stdout.decode("utf-8", errors="replace")
                for serial in (6, 1000):
                    vector = f"VECTOR {serial} {encode_invite(serial)}"
                    if vector not in output:
                        raise AssertionError("Native/Python credential mismatch")
                print(output, end="")
            solved = subprocess.run([sys.executable, str(ROOT / "organizer" / "solve.py"), "redeem", "127.0.0.1", str(port)], check=True, capture_output=True)
            if FLAG.encode() not in solved.stdout:
                raise AssertionError("Independent solution failed")
            print("PASS: independent credential-forging solution retrieved the instance flag")

            with tempfile.TemporaryDirectory(prefix="kandao-terminal-") as data_dir:
                subprocess.run(
                    [sys.executable, str(ROOT / "tests" / "make_fixture.py"), data_dir, "--phase", "ready"],
                    check=True,
                    capture_output=True,
                )
                commands = f"127.0.0.1:{port}\n2\n主账号\n1234\n3\n0\n".encode("utf-8")
                terminal = subprocess.run(
                    [str(ROOT / "dist" / "week1" / "player" / "KanYiDao.exe"), "--data-dir", data_dir],
                    input=commands,
                    capture_output=True,
                    timeout=10,
                    check=True,
                )
                if FLAG.encode() not in terminal.stdout:
                    raise AssertionError("Terminal client did not complete the real player flow")
                print("PASS: packaged terminal client logged in and redeemed the instance flag")

            with tempfile.TemporaryDirectory(prefix="kandao-full-flow-") as data_dir:
                directory = Path(data_dir)
                client = ROOT / "dist" / "week1" / "player" / "KanYiDao.exe"

                def play(commands):
                    run = subprocess.run([str(client), "--data-dir", data_dir], input=(f"127.0.0.1:{port}\n" + commands).encode(),
                                         capture_output=True, timeout=15, check=True)
                    return run.stdout.decode("utf-8")

                play("1\n主账号\n1234\n1\n0\n")
                save = directory / "save.dat"
                for next_serial, commands in (
                    (6, "1\n小六\n1234\n4\n2\n主账号\n1234\n2\nKD-13572461\n2\nKD-1357246E\n3\n0\n"),
                    (1000, "1\n小千\n1234\n4\n2\n主账号\n1234\n2\nKD-13572780\n3\n3\n0\n"),
                ):
                    subprocess.run([sys.executable, str(ROOT / "organizer" / "solve.py"),
                                    "patch", str(save), "--next", str(next_serial)], check=True, capture_output=True)
                    output = play(commands)
                if output.count(FLAG) < 2:
                    raise AssertionError("Full player flow/replayed redemption failed")
                raw = save.read_bytes()
                if raw[:4] != b"KDD3" or struct.unpack_from("<III", raw, 4) != (3, 3, 1000):
                    raise AssertionError("Unexpected fixed save header")
                if len(raw) != 16 + 3 * 114 or FLAG.encode() in raw:
                    raise AssertionError("Unexpected record size or persisted flag")
                if struct.unpack_from("<I", raw, 16 + 78)[0] != 5:
                    raise AssertionError("Final phase was not saved")
                output = play("2\n主账号\n4321\n2\n主账号\n1234\n3\n0\n")
                if "用户名或本地 PIN 不正确" not in output or FLAG not in output:
                    raise AssertionError("Login rejection/restarted redemption failed")
                if "设置比赛实例" in output or "可以连接实例" in output:
                    raise AssertionError("Activity menus must not expose an instance connection action")
                if len(list(directory.glob("*.bak.*"))) != 2:
                    raise AssertionError("Counter patches must preserve backups")
                print("PASS: startup connection, registration, serial 9 normal assist, both stages, restart and automatic redemption")
                invalid_saves = [raw[:8], raw[:-1], b"KDD2" + raw[4:]]
                for offset, data in ((8, struct.pack("<I", 4097)),
                                     (16 + 4, b"X" * 49),
                                     (16, struct.pack("<I", 2)),
                                     (16 + 78, struct.pack("<I", 0)),
                                     (16 + 82, struct.pack("<I", 10000))):
                    broken = bytearray(raw)
                    broken[offset:offset + len(data)] = data
                    invalid_saves.append(broken)
                for broken in invalid_saves:
                    save.write_bytes(broken)
                    run = subprocess.run([str(client), "--data-dir", data_dir], input=f"127.0.0.1:{port}\n0\n".encode(),
                                         capture_output=True, timeout=5)
                    if run.returncode != 1:
                        raise AssertionError("Malformed fixed record was not rejected")
                print("PASS: malformed/truncated saves, excessive counts, unterminated fields, mismatched codes and invalid state rejected")

            with tempfile.TemporaryDirectory(prefix="kandao-entry-gate-") as data_dir:
                client = ROOT / "dist" / "week1" / "player" / "KanYiDao.exe"
                run = subprocess.run([str(client), "--data-dir", data_dir],
                                     input=b"127.0.0.1:1\n1\nowner\n1234\n0\n", capture_output=True, timeout=15, check=True)
                if "注册账号".encode() in run.stdout or (Path(data_dir) / "save.dat").exists():
                    raise AssertionError("Unavailable instance allowed local registration")
                run = subprocess.run([str(client), "--data-dir", data_dir],
                                     input=f"127.0.0.1:1\nnc 127.0.0.1 {port}\n0\n".encode(),
                                     capture_output=True, timeout=15, check=True)
                if "连接成功".encode() not in run.stdout or "注册账号".encode() not in run.stdout:
                    raise AssertionError("Failed startup connection could not be retried")
                class WrongService(socketserver.BaseRequestHandler):
                    def handle(self):
                        self.request.recv(4096)
                        self.request.sendall(b'{"ok":true,"flag":"wrong-service"}\n')
                with socketserver.TCPServer(("127.0.0.1", 0), WrongService) as wrong:
                    worker = threading.Thread(target=wrong.serve_forever, daemon=True)
                    worker.start()
                    try:
                        run = subprocess.run([str(client), "--data-dir", data_dir],
                                             input=f"127.0.0.1:{wrong.server_address[1]}\n0\n".encode(),
                                             capture_output=True, timeout=15, check=True)
                        if "注册账号".encode() in run.stdout:
                            raise AssertionError("Wrong protocol response allowed entry")
                    finally:
                        wrong.shutdown()
                        worker.join()
                print("PASS: entry requires a valid ping; failed connections and wrong services cannot reach account menus")

            class RetryService(socketserver.BaseRequestHandler):
                attempts = 0

                def handle(self):
                    with self.request.makefile("rb") as stream:
                        request = json.loads(stream.readline(4097))
                    if request.get("op") == "ping":
                        response = {"ok": True}
                    else:
                        RetryService.attempts += 1
                        if RetryService.attempts == 1:
                            return
                        response = {"ok": True, "flag": FLAG}
                    self.request.sendall(json.dumps(response).encode() + b"\n")

            with tempfile.TemporaryDirectory(prefix="kandao-redeem-retry-") as data_dir:
                subprocess.run([sys.executable, str(ROOT / "tests" / "make_fixture.py"), data_dir,
                                "--phase", "ready"], check=True, capture_output=True)
                with socketserver.TCPServer(("127.0.0.1", 0), RetryService) as retry:
                    worker = threading.Thread(target=retry.serve_forever, daemon=True)
                    worker.start()
                    try:
                        run = subprocess.run([str(client), "--data-dir", data_dir],
                                             input=f"127.0.0.1:{retry.server_address[1]}\n2\n主账号\n1234\n3\n3\n0\n".encode(),
                                             capture_output=True, timeout=15, check=True)
                        if RetryService.attempts != 2 or FLAG.encode() not in run.stdout:
                            raise AssertionError("Automatic reward request could not be retried after connection loss")
                    finally:
                        retry.shutdown()
                        worker.join()
                print("PASS: interrupted redemption retries automatically against the startup address without an extra connection menu")
        finally:
            server.shutdown()
            thread.join()
    env = dict(os.environ)
    for name in ("FLAG", "SYC_FLAG", "FLAG_ENV_NAME", "FLAG_WRAP"):
        env.pop(name, None)
    missing = subprocess.run([sys.executable, str(ROOT / "server" / "server.py")], env=env, capture_output=True)
    if missing.returncode == 0 or b"Set FLAG" not in missing.stderr:
        raise AssertionError("Missing production flag must fail closed")
    print("PASS: service refuses startup without a platform flag")


if __name__ == "__main__":
    main()
