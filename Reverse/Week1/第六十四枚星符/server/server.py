#!/usr/bin/env python3
"""Deployment wrapper for final/6/test.py; puzzle protocol is preserved."""
import argparse
import base64
import os
import secrets
import socket
import socketserver
import threading

STANDARD = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/"
MAX_LINE = 4096
CLIENT_TIMEOUT = 30
MAX_CONNECTIONS = 64
MAX_QUERIES = 3
LIMIT_MESSAGE = b"The starry sky will not answer you endlessly.\n"
DEFAULT_FLAG_ENV_NAME = "SYC_FLAG"
DEFAULT_FLAG_WRAP = "SYC"


def custom_b64encode(data: bytes, table: str) -> str:
    return base64.b64encode(data).decode("ascii").translate(str.maketrans(STANDARD, table))


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.request.settimeout(CLIENT_TIMEOUT)
        chars = list(STANDARD)
        secrets.SystemRandom().shuffle(chars)
        table = "".join(chars)
        try:
            self.wfile.write(f"flag: {custom_b64encode(self.server.flag.encode('utf-8'), table)}\n".encode("ascii"))
            self.wfile.write(b"Send text to encode (empty line to quit):\n")
            queries = 0
            while queries < MAX_QUERIES:
                line = self.rfile.readline(MAX_LINE + 2)
                if not line:
                    return
                raw = line[:-1] if line.endswith(b"\n") else line
                if raw.endswith(b"\r"):
                    raw = raw[:-1]
                if len(raw) > MAX_LINE:
                    self.wfile.write(b"error: input too long\n")
                    return
                if not raw:
                    return
                # Preserve the original UTF-8 text oracle semantics.
                value = raw.decode("utf-8", errors="replace").encode("utf-8")
                self.wfile.write((custom_b64encode(value, table) + "\n").encode("ascii"))
                queries += 1
            self.wfile.write(LIMIT_MESSAGE)
        except socket.timeout:
            return
        except (OSError, ConnectionError):
            return


class Server(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 64

    def __init__(self, address, flag):
        self.flag = flag
        self.slots = threading.BoundedSemaphore(MAX_CONNECTIONS)
        super().__init__(address, Handler)

    def process_request(self, request, address):
        if not self.slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, address)
        except BaseException:
            self.slots.release()
            raise

    def process_request_thread(self, request, address):
        try:
            super().process_request_thread(request, address)
        finally:
            self.slots.release()


def load_flag() -> str:
    full_flag = os.environ.get("FLAG")
    if full_flag:
        flag = full_flag
    else:
        env_name = os.environ.get("FLAG_ENV_NAME", DEFAULT_FLAG_ENV_NAME)
        token = os.environ.get(env_name)
        if not token:
            raise SystemExit(f"FLAG or {env_name} environment variable is required")
        wrapper = os.environ.get("FLAG_WRAP", DEFAULT_FLAG_WRAP)
        if token.startswith(f"{wrapper}{{") and token.endswith("}"):
            flag = token
        else:
            flag = f"{wrapper}{{{token}}}"
    if "\n" in flag or "\r" in flag:
        raise SystemExit("FLAG must be a single line")
    return flag


def main():
    flag = load_flag()
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default=os.environ.get("HOST", "0.0.0.0"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("PORT", "12345")))
    args = parser.parse_args()
    with Server((args.host, args.port), flag) as server:
        print(f"Listening on {server.server_address[0]}:{server.server_address[1]}", flush=True)
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__ == "__main__":
    main()
