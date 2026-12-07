"""RPC 白名单代理：只转发方法名，不解析载荷（支持 JSON-RPC batch）。"""

import json
import urllib.request


def _error(handler, request_id, code, message):
    handler.reply_json({"jsonrpc": "2.0", "id": request_id,
                        "error": {"code": code, "message": message}})


def _allowed_batch(requests, whitelist):
    """返回第一个不在白名单里的方法；全部放行时返回 None。"""
    for item in requests:
        if not isinstance(item, dict):
            return ""
        method = item.get("method", "")
        if method not in whitelist:
            return method
    return None


def handle(handler, cfg):
    raw = handler.body()
    if raw is None:
        return
    try:
        request = json.loads(raw or b"{}")
    except json.JSONDecodeError:
        _error(handler, None, -32700, "parse error")
        return

    if isinstance(request, list):
        # viem 默认把并行读请求合并成 batch；逐条检查方法名后原样转发。
        if not request:
            _error(handler, None, -32600, "empty batch")
            return
        blocked = _allowed_batch(request, cfg.whitelist)
        if blocked is not None:
            _error(handler, None, -32601, f"method not allowed: {blocked}")
            return
        request_id = None
    elif isinstance(request, dict):
        method = request.get("method", "")
        if method not in cfg.whitelist:
            _error(handler, request.get("id"), -32601, f"method not allowed: {method}")
            return
        request_id = request.get("id")
    else:
        _error(handler, None, -32600, "invalid request")
        return

    req = urllib.request.Request(
        cfg.rpc_upstream, raw, {"content-type": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            payload = resp.read()
    except Exception as exc:  # noqa: BLE001
        _error(handler, request_id, -32603, str(exc))
        return

    handler.send_response(200)
    handler.send_header("content-type", "application/json")
    handler.send_header("content-length", str(len(payload)))
    handler.end_headers()
    handler.wfile.write(payload)
