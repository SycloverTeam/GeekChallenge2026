#!/usr/bin/env python3
"""flagd - internal flag service.

Deliberately boring:

  * it publishes no ports, so it is only reachable from inside the compose
    network
  * it never writes the flag to disk, so no image or volume carries it
  * GET / advertises its own endpoint list, which is how the console finds out
    what to point a datasource probe at

The intended way in is the admin-only datasource prober in the session
service, which lets an operator verify that a database host is reachable
before saving the datasource.
"""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = int(os.environ.get("FLAGD_PORT", "8080"))
BIND = os.environ.get("FLAGD_BIND", "0.0.0.0")
FLAG = os.environ.get("FLAG") or "SYC{local_development_flag}"

INDEX = {
    "service": "flagd",
    "version": "1.0.0",
    "endpoints": ["/health", "/flag"],
}


class Handler(BaseHTTPRequestHandler):
    server_version = "flagd/1.0"
    sys_version = ""

    def _json(self, code, payload):
        body = json.dumps(payload).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0].rstrip("/") or "/"

        if path == "/":
            self._json(200, INDEX)
        elif path == "/health":
            self._json(200, {"status": "ok"})
        elif path == "/flag":
            self._json(200, {"flag": FLAG})
        else:
            self._json(404, {"error": "not found"})

    def log_message(self, fmt, *args):
        sys.stderr.write("[flagd] %s %s\n" % (self.address_string(), fmt % args))


if __name__ == "__main__":
    ThreadingHTTPServer((BIND, PORT), Handler).serve_forever()
