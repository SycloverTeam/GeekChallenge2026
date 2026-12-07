"""flag 门：nonce + FlagNFT 所有权 + 验签。"""

import json
import time

from ..services.cast import signature_matches
from ..services.chain import flag_owner
from .nonce import consume


def handle(handler, cfg):
    raw = handler.body()
    if raw is None:
        return
    try:
        request = json.loads(raw or b"{}")
        player_id = int(request["playerId"])
        nonce = str(request["nonce"])
        signature = str(request["signature"])
    except (json.JSONDecodeError, KeyError, ValueError):
        handler.reply_json({"error": "请求需要 {playerId, nonce, signature}"}, 400)
        return

    expiry = consume(nonce)
    if expiry is None or expiry < time.time():
        handler.reply_json({"error": "nonce 无效或已过期"}, 400)
        return
    if not (cfg.flag_nft and cfg.player_address):
        handler.reply_json({"error": "容器未配置 FlagNFT 或玩家地址"}, 500)
        return

    try:
        owner = flag_owner(cfg)
    except Exception as exc:  # noqa: BLE001
        handler.reply_json({"error": f"读链失败：{exc}"}, 500)
        return

    if owner.lower() != cfg.player_address.lower():
        handler.reply_json({"error": "尚未持有 FlagNFT"}, 403)
        return

    if not signature_matches(owner, f"{cfg.instance}:{nonce}", signature):
        handler.reply_json({"error": "签名与 ownerOf 不符"}, 403)
        return

    handler.reply_json({"flag": cfg.flag})
