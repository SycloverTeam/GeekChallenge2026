"""用玩家私钥做 EIP-191 签名（玩家私钥本就是公开的开发密钥）。"""

import json

from ..services.cast import sign_message


def handle(handler, cfg):
    raw = handler.body()
    if raw is None:
        return
    try:
        request = json.loads(raw or b"{}")
        message = str(request["message"])
    except (json.JSONDecodeError, KeyError):
        handler.reply_json({"error": "请求需要 {message}"}, 400)
        return

    if not cfg.player_private_key:
        handler.reply_json({"error": "容器未配置玩家私钥"}, 500)
        return

    try:
        handler.reply_json({"signature": sign_message(cfg.player_private_key, message)})
    except RuntimeError as exc:
        handler.reply_json({"error": str(exc)}, 500)
