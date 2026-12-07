"""把阶段交易转发到固定目标；服务器不解析参数，但每个目标只放行固定 selector。"""

import json

from ..services.cast import send_calldata

# 只允许这些目标；不接受任意地址。
TARGETS = {
    "setPhase": "game",
    "setMods": "game",
    "settle": "game",
    "swap": "market",
    "stepBots": "bot_driver",
    "playerBot": "player_bot",
    "phaseStep": "phase_driver",
    "phaseProduce": "game",
    "buyFlag": "flag_vault",
    "approveToken": "token",
    "approveWeth": "weth",
}

# 每个 target 只放行固定 selector；参数仍由合约自己校验。
SELECTORS = {
    "setPhase": {"0xc03afb59"},       # setPhase(uint8)
    "setMods": {"0x8034149d"},        # setMods(uint8)
    "settle": {
        "0x11da60b4",                 # settle()
        "0x0b544ca2",                 # 旧版 settle(bytes,proof)
    },
    "swap": {"0xd96073cf"},           # swap(uint256,uint256)
    "stepBots": {"0xe25fe175", "0x8b4a9e9e", "0x2f6d9711", "0x233873a9"},
    "playerBot": {
        "0x47e7ef24",                 # deposit(address,uint256)
        "0x51cff8d9",                 # withdraw(address)
        "0xd79875eb",                 # sell(uint256,uint256)
        "0xd6febde8",                 # buy(uint256,uint256)
        "0xda7a2162",                 # lp(uint256)
        "0xf8258f28",                 # removeLp(uint256)
    },
    "phaseStep": {"0xea105ac7"},      # advance()
    "phaseProduce": {"0xfec77511"},   # produce(bytes,proof)
    "buyFlag": {"0x942cfe42"},        # buyFlag()
    "approveToken": {"0x095ea7b3"},   # approve(address,uint256)
    "approveWeth": {"0x095ea7b3"},    # approve(address,uint256)
}


def handle(handler, cfg):
    raw = handler.body()
    if raw is None:
        return
    try:
        request = json.loads(raw or b"{}")
        target = str(request["target"])
        data = str(request["data"])
    except (json.JSONDecodeError, KeyError):
        handler.reply_json({"error": "请求需要 {target, data}"}, 400)
        return

    attr = TARGETS.get(target)
    if attr is None:
        handler.reply_json({"error": f"target 不在白名单：{target}"}, 400)
        return
    if not data.startswith("0x") or len(data) < 10:
        handler.reply_json({"error": "data 必须是 0x 十六进制 calldata"}, 400)
        return
    selector = data[:10].lower()
    if selector not in SELECTORS.get(target, set()):
        handler.reply_json({"error": f"selector 不在白名单：{selector}"}, 400)
        return
    address = getattr(cfg, attr, "")
    if not (address and cfg.player_private_key):
        handler.reply_json({"error": "容器未配置阶段合约地址或玩家私钥"}, 500)
        return

    try:
        handler.reply_json(send_calldata(cfg.rpc_upstream, address, cfg.player_private_key, data))
    except RuntimeError as exc:
        handler.reply_json({"error": str(exc)}, 400)
