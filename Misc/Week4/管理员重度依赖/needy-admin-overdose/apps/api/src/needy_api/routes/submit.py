"""把浏览器算好的 calldata 用玩家私钥发出去；服务器不解析载荷。"""

import json

from ..services.cast import send_calldata


def handle(handler, cfg):
    raw = handler.body()
    if raw is None:
        return
    try:
        request = json.loads(raw or b"{}")
        data = str(request["data"])
    except (json.JSONDecodeError, KeyError):
        handler.reply_json({"error": "请求需要 {data}"}, 400)
        return

    if not data.startswith("0x") or len(data) != 970:
        handler.reply_json({"error": "data 必须是新的 submit 编码（15 个静态字）"}, 400)
        return
    try:
        submitted_player = int(data[-64:], 16)
    except ValueError:
        handler.reply_json({"error": "playerId 不是十六进制"}, 400)
        return
    if not cfg.player_id:
        handler.reply_json({"error": "容器未配置 PLAYER_ID"}, 500)
        return
    if submitted_player != cfg.player_id:
        handler.reply_json({"error": "playerId 与实例不符"}, 403)
        return
    if not (cfg.contract and cfg.player_private_key):
        handler.reply_json({"error": "容器未配置合约或玩家私钥"}, 500)
        return

    try:
        handler.reply_json(
            send_calldata(cfg.rpc_upstream, cfg.contract, cfg.player_private_key, data)
        )
    except RuntimeError as exc:
        handler.reply_json({"error": str(exc)}, 400)
