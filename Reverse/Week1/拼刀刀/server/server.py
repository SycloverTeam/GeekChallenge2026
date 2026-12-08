"""One newline-delimited JSON request per TCP connection. No account database."""
import json
import os
import socketserver
import threading

from protocol import redeem

MAX_LINE = 4096
SLOTS = threading.BoundedSemaphore(64)


def load_flag(environ):
    flag = environ.get("FLAG", "")
    if not flag:
        env_name = environ.get("FLAG_ENV_NAME", "SYC_FLAG")
        token = environ.get(env_name, "")
        wrapper = environ.get("FLAG_WRAP", "SYC")
        if token:
            prefix = wrapper + "{"
            flag = token if token.startswith(prefix) and token.endswith("}") else f"{wrapper}{{{token}}}"
    if not flag or len(flag) > 512 or not flag.isascii() or any(ord(c) < 32 or ord(c) > 126 for c in flag):
        raise SystemExit("Set FLAG to a complete flag, or provide the platform token through SYC_FLAG/FLAG_ENV_NAME.")
    return flag


def reject_constant(value):
    raise ValueError("non-standard JSON constant")


class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(5)
        try:
            line = self.rfile.readline(MAX_LINE + 1)
            if not line.endswith(b"\n") or len(line) > MAX_LINE:
                response = {"ok": False, "error": "BAD_REQUEST"}
            else:
                request = json.loads(line.decode("utf-8"), parse_constant=reject_constant)
                response = redeem(request, self.server.flag)
            self.wfile.write(json.dumps(response, ensure_ascii=True, separators=(",", ":")).encode() + b"\n")
        except (ValueError, UnicodeError, RecursionError):
            try:
                self.wfile.write(b'{"ok":false,"error":"BAD_REQUEST"}\n')
            except OSError:
                pass
        except OSError:
            pass


class Server(socketserver.ThreadingMixIn, socketserver.TCPServer):
    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 64

    def process_request(self, request, client_address):
        if not SLOTS.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except BaseException:
            SLOTS.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            SLOTS.release()


def main():
    flag = load_flag(os.environ)
    host, port = os.environ.get("HOST", "0.0.0.0"), int(os.environ.get("PORT", "8888"))
    with Server((host, port), Handler) as server:
        server.flag = flag
        print(f"KanYiDao listening on {host}:{port}", flush=True)
        server.serve_forever(poll_interval=0.5)


if __name__ == "__main__":
    main()
