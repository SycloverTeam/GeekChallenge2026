#!/usr/bin/env python3
"""容器入口服务：静态前端 + RPC 方法白名单代理 + flag 门。

    GET  /                静态文件
    POST /rpc             只转发白名单里的 JSON-RPC 方法
    GET  /nonce           发一个一次性 nonce
    POST /flag            校验玩家签名 + FlagNFT 所有权后发放 flag
    POST /submit          用玩家私钥转发浏览器算好的 calldata
    POST /game            把阶段交易转发到固定目标（Game/Market/FlagVault/bots/PlayerBot）
    POST /sign            玩家私钥 EIP-191 签名

所有业务逻辑都在合约里；这里只做管线，绝不解析载荷内容。
"""

import http.server
import json
import os
import socketserver
import sys

from .config import load
from .routes import flag, game, nonce, rpc, sign, submit

ROUTES = {
    "/rpc": rpc.handle,
    "/flag": flag.handle,
    "/submit": submit.handle,
    "/game": game.handle,
    "/sign": sign.handle,
}


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        self.cfg = load()
        super().__init__(*args, directory=self.cfg.web_root, **kwargs)

    def end_headers(self):
        # 开发/CTF 场景：静态资源一律不缓存，避免浏览器拿旧的 ES 模块
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    # ---------- 读 ----------

    def do_GET(self):
        path = self.path.split("?")[0]
        if path == "/nonce":
            nonce.handle(self, self.cfg)
            return
        super().do_GET()

    # ---------- 写 ----------

    def do_POST(self):
        path = self.path.split("?")[0]
        route = ROUTES.get(path)
        if route is None:
            self.send_error(404)
            return
        route(self, self.cfg)

    def body(self):
        length = int(self.headers.get("content-length", 0))
        if length > 1_000_000:
            self.send_error(413)
            return None
        return self.rfile.read(length)

    def reply_json(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json; charset=utf-8")
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        sys.stderr.write("[server] " + (fmt % args) + "\n")


def main():
    port = int(os.environ.get("PORT", "8080"))
    socketserver.TCPServer.allow_reuse_address = True
    with socketserver.ThreadingTCPServer(("0.0.0.0", port), Handler) as httpd:
        print(f"[server] listening on :{port}  rpc -> {load().rpc_upstream}")
        httpd.serve_forever()


if __name__ == "__main__":
    main()
