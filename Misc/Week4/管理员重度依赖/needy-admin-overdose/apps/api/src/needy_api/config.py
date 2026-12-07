"""运行时配置：只读环境变量，不含业务判定。"""

import os
from dataclasses import dataclass
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]

# 默认拒绝：只放行这一组方法。anvil_/debug_/personal_/eth_sendTransaction 一律不放。
WHITELIST = frozenset({
    "eth_call", "eth_getLogs", "eth_getTransactionByHash", "eth_getTransactionReceipt",
    "eth_sendRawTransaction", "eth_chainId", "eth_blockNumber", "eth_estimateGas",
    "eth_gasPrice", "eth_maxPriorityFeePerGas", "eth_feeHistory", "eth_getBalance", "eth_getTransactionCount", "eth_getCode",
    "eth_getBlockByNumber", "eth_getBlockByHash", "net_version", "web3_clientVersion",
})

# 通关状态镜像「最新那张收据」的验证标记；收据是真 ERC-721，持有者按 tokenId 查。
SELECTOR_APPROVED = "0x121baa5a"    # approved(uint64)
SELECTOR_LATEST = "0x5b98a34c"      # latestToken(uint64)
SELECTOR_OWNER_OF = "0x6352211e"    # ownerOf(uint256)


@dataclass(frozen=True)
class Config:
    web_root: str
    rpc_upstream: str
    contract: str
    game: str
    market: str
    token: str
    weth: str
    flag_nft: str
    flag_vault: str
    bot_driver: str
    player_bot: str
    phase_driver: str
    pool_manager: str
    hook: str
    flag_price: str
    flag_token_id: int
    player_address: str
    player_id: int
    flag: str
    player_private_key: str
    instance: str
    nonce_ttl: int
    whitelist: frozenset


def load() -> Config:
    return Config(
        web_root=os.environ.get("WEB_ROOT", str(REPO_ROOT / "apps" / "web" / "dist")),
        rpc_upstream=os.environ.get("RPC_UPSTREAM", "http://127.0.0.1:8545"),
        contract=os.environ.get("CONTRACT", ""),
        game=os.environ.get("GAME", ""),
        market=os.environ.get("MARKET", ""),
        token=os.environ.get("TOKEN", ""),
        weth=os.environ.get("WETH", ""),
        flag_nft=os.environ.get("FLAG_NFT", ""),
        flag_vault=os.environ.get("FLAG_VAULT", ""),
        bot_driver=os.environ.get("BOT_DRIVER", ""),
        player_bot=os.environ.get("PLAYER_BOT", ""),
        phase_driver=os.environ.get("PHASE_DRIVER", ""),
        pool_manager=os.environ.get("POOL_MANAGER", ""),
        hook=os.environ.get("HOOK", ""),
        flag_price=os.environ.get("FLAG_PRICE", ""),
        flag_token_id=int(os.environ.get("FLAG_TOKEN_ID", "1")),
        player_address=os.environ.get("PLAYER_ADDRESS", ""),
        player_id=int(os.environ.get("PLAYER_ID", "0")),
        flag=os.environ.get("FLAG", ""),
        player_private_key=os.environ.get("PLAYER_PRIVATE_KEY", ""),
        instance=os.environ.get("INSTANCE_ID", "geek2026"),
        nonce_ttl=int(os.environ.get("NONCE_TTL", "300")),
        whitelist=WHITELIST,
    )
