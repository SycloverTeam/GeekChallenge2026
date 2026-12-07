"""链上只读查询：eth_call 白名单代理所依赖的最小封装。"""

import json
import urllib.request

from ..config import SELECTOR_APPROVED, SELECTOR_LATEST, SELECTOR_OWNER_OF, Config


def encode_uint64_call(selector: str, value: int) -> str:
    """把 uint64 参数编码成 32 字节 calldata。"""
    return selector + hex(int(value))[2:].rjust(64, "0")


def eth_call_to(cfg: Config, contract: str, data: str) -> str:
    body = json.dumps({
        "jsonrpc": "2.0", "id": 1, "method": "eth_call",
        "params": [{"to": contract, "data": data}, "latest"],
    }).encode()
    req = urllib.request.Request(cfg.rpc_upstream, body, {"content-type": "application/json"})
    with urllib.request.urlopen(req, timeout=10) as resp:
        payload = json.load(resp)
    if "error" in payload:
        raise RuntimeError(payload["error"])
    return payload["result"]


def eth_call(cfg: Config, data: str) -> str:
    return eth_call_to(cfg, cfg.contract, data)


def read_uint64_call(cfg: Config, selector: str, player_id: int) -> str:
    return eth_call(cfg, encode_uint64_call(selector, player_id))


def latest_token(cfg: Config, player_id: int) -> int:
    return int(read_uint64_call(cfg, SELECTOR_LATEST, player_id), 16)


def owner_of(cfg: Config, player_id: int) -> str:
    """玩家名下最新那张收据的持有人（真 ERC-721）。"""
    token = latest_token(cfg, player_id)
    if token == 0:  # 还没有任何收据：ownerOf(0) 会 revert，这里直接给零地址
        return "0x" + "0" * 40
    return "0x" + read_uint64_call(cfg, SELECTOR_OWNER_OF, token)[-40:]


def is_approved(cfg: Config, player_id: int) -> bool:
    """基础生产是否达标（保留给阶段流程/调试读取，不再直接决定 flag）。"""
    return int(read_uint64_call(cfg, SELECTOR_APPROVED, player_id), 16) == 1


def owner_of_token(cfg: Config, contract: str, token_id: int) -> str:
    data = SELECTOR_OWNER_OF + hex(int(token_id))[2:].rjust(64, "0")
    return "0x" + eth_call_to(cfg, contract, data)[-40:]


def flag_owner(cfg: Config) -> str:
    """FlagNFT 的当前持有人；还没铸出时视为零地址，让 /flag 返回 403。"""
    if not cfg.flag_nft:
        raise RuntimeError("容器未配置 FlagNFT")
    try:
        return owner_of_token(cfg, cfg.flag_nft, cfg.flag_token_id)
    except RuntimeError as exc:
        if "nonexistent" in str(exc):
            return "0x" + "0" * 40
        raise
