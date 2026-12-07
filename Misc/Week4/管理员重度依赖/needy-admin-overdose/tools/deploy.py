#!/usr/bin/env python3
"""部署生产收据与官方 v4 core，并写出前端配置。容器启动时跑一次。

部署顺序：Groth16Verifier → ProductionReceipt → WETH/ProductToken/FlagNFT/FlagVault
→ RewardVerifier → 官方 v4 PoolManager（viair）→ salted HouseHook → house 池/流动性
→ GameV4（reward zk 生产）/PhaseDriver → BotDriver/PlayerBot。
要求表对齐 zk 电路的要求表产物，顺序即公开输出顺序。

需要的环境变量：ADMIN_PRIVATE_KEY、PLAYER_ID、PLAYER_ADDRESS，可选 RPC_URL / CHAIN_ID。
"""

import json
import os
import re
import subprocess
import sys

from eth_hash.auto import keccak

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CONTRACTS = os.path.join(ROOT, "packages", "contracts")
BOOK = os.path.join(ROOT, "data", "recipe.json")
DIST = os.path.join(ROOT, "apps", "web", "dist")
CHECK_LOCK = os.path.join(ROOT, "tools", "check-lock.py")

ETHER = 10**18
# 官方 v4 house pool：WETH/ProductToken，价格 0.0001 WETH/token（tick ±92103）。
POOL_WETH = int(os.environ.get("POOL_WETH", "100"))
TOKEN_RESERVE = int(os.environ.get("TOKEN_RESERVE", "1100000"))
HOUSE_WETH = int(os.environ.get("HOUSE_WETH", "102"))
HOUSE_LIQ = int(os.environ.get("HOUSE_LIQ", "10000000000000000000000"))  # 1e22
PRIZE_WETH = float(os.environ.get("PRIZE_WETH", "0.5"))
PRODUCTION = int(os.environ.get("PRODUCTION", "1000"))
REFERENCE = int(os.environ.get("REFERENCE", "100000000000000"))  # 0.0001 WETH/token, 1e18 定点
PHASE_DURATION = int(os.environ.get("PHASE_DURATION", "600"))
ARB_WETH = int(os.environ.get("ARB_WETH", "10"))
ARB_TOKEN = int(os.environ.get("ARB_TOKEN", "1000"))
SANDWICH_WETH = int(os.environ.get("SANDWICH_WETH", "10"))
LP_WETH = int(os.environ.get("LP_WETH", "10"))


def run(*args, cwd=None, env=None):
    proc = subprocess.run(args, capture_output=True, text=True, cwd=cwd, env=env)
    if proc.returncode != 0:
        sys.exit(f"[deploy] 命令失败：{' '.join(args)}\n{proc.stdout}\n{proc.stderr}")
    return proc.stdout


def arr(xs):
    return "[" + ",".join(str(x) for x in xs) + "]"


def create2_address(deployer, salt, init_hash):
    return "0x" + keccak(b"\xff" + bytes.fromhex(deployer[2:]) + salt + init_hash)[12:].hex()


def mine_salt(deployer, init_code, want, mask=0x3FFF):
    """挖 CREATE2 salt，使部署地址低 14 位等于 want。"""
    init_hash = keccak(init_code)
    for i in range(2_000_000):
        salt = i.to_bytes(32, "big")
        if int(create2_address(deployer, salt, init_hash)[2:], 16) & mask == want:
            return "0x" + salt.hex(), init_hash
    raise SystemExit("[deploy] hook salt not found")


def main():
    rpc = os.environ.get("RPC_URL", "http://127.0.0.1:8545")
    admin_pk = os.environ.get("ADMIN_PRIVATE_KEY")
    if not admin_pk:
        sys.exit("[deploy] 缺少 ADMIN_PRIVATE_KEY")
    player_id = int(os.environ["PLAYER_ID"])
    player_addr = os.environ["PLAYER_ADDRESS"]
    chain_id = int(os.environ.get("CHAIN_ID", "31337"))

    # 部署前强制校验：recipe / circuit / verifier / zkey 必须与锁文件一致。
    run("python3", CHECK_LOCK, "--runtime")

    # 要求表 = 真实书里带 targetRate 的产物；顺序即电路公开输出顺序
    book = json.load(open(BOOK, encoding="utf-8"))
    targets = [(i, p) for i, p in enumerate(book["products"]) if "targetRate" in p]
    ids = [i for i, _ in targets]
    rates = [p["targetRate"] for _, p in targets]
    required = [True] * len(targets)
    assert len(targets) == 4, "公开信号数应等于要求表产物数（电路按此生成）"

    def deploy(target, *constructor_args, profile=None, private_key=None, salt=None):
        # `forge create` 的 --constructor-args 是贪婪的：合约路径必须写在它前面
        env = dict(os.environ)
        if profile:
            env["FOUNDRY_PROFILE"] = profile
        cmd = [
            "forge", "create", "--offline", "--broadcast",
            "--rpc-url", rpc, "--private-key", private_key or admin_pk,
        ]
        if salt:
            cmd += ["--salt", salt]
        cmd += [target]
        out = run(
            *cmd,
            *(["--constructor-args", *constructor_args] if constructor_args else []),
            cwd=CONTRACTS, env=env,
        )
        match = re.search(r"Deployed to:\s*(0x[0-9a-fA-F]{40})", out)
        if not match:
            sys.exit(f"[deploy] 解析部署地址失败：\n{out}")
        return match.group(1)

    def send_to(target, sig, *args):
        run("cast", "send", target, sig, *map(str, args),
            "--legacy", "--rpc-url", rpc, "--private-key", admin_pk)

    def send_data(target, data, private_key=None):
        run("cast", "send", target, data, "--legacy",
            "--rpc-url", rpc, "--private-key", private_key or admin_pk)

    def call_addr(target, sig):
        out = run("cast", "call", target, sig, "--rpc-url", rpc).strip()
        return out.splitlines()[-1].split()[0]

    def call_uint(target, sig, *args):
        # `--` 让 cast 接受负 tick 这类以 - 开头的参数
        out = run("cast", "call", "--rpc-url", rpc, target, sig, "--", *map(str, args)).strip()
        return out.splitlines()[-1].split()[0]

    verifier = deploy("src/deprecated/Groth16Verifier.sol:Groth16Verifier")
    print(f"[deploy] Groth16Verifier = {verifier}")
    address = deploy("src/deprecated/ProductionReceipt.sol:ProductionReceipt", verifier)
    print(f"[deploy] ProductionReceipt = {address}")

    send_to(
        address,
        "setRequirements(uint32[],uint32[],bool[])",
        arr(ids),
        arr(rates),
        "[" + ",".join("true" if r else "false" for r in required) + "]",
    )
    print(f"[deploy] 要求表 产物 {ids} = {rates}（required={required}）")

    # ---------- 官方 v4 core / house pool / 本版合约 ----------
    admin_addr = run("cast", "wallet", "address", "--private-key", admin_pk).strip()
    weth = deploy("src/market/WETH.sol:WETH")
    token = deploy("src/rewards/ProductToken.sol:ProductToken", '"Needy Product"', '"NPRD"')
    nft = deploy("src/flag/FlagNFT.sol:FlagNFT")
    vault = deploy("src/flag/FlagVault.sol:FlagVault", weth, nft, str(int(PRIZE_WETH * ETHER)))

    manager = deploy("src/v4-official/PoolManager.sol:PoolManager", admin_addr)

    run("forge", "build", "--offline", cwd=CONTRACTS)
    artifact = json.load(open(os.path.join(CONTRACTS, "out/HouseHook.sol/HouseHook.json"), encoding="utf-8"))
    hook_init = bytes.fromhex(artifact["bytecode"]["object"][2:]) + bytes.fromhex(admin_addr[2:]).rjust(32, b"\x00")
    create2_deployer = deploy("src/game/core/Create2Deployer.sol:Create2Deployer")
    hook_salt, hook_hash = mine_salt(create2_deployer, hook_init, 0xC0)
    send_to(create2_deployer, "deploy(bytes,bytes32)", "0x" + hook_init.hex(), hook_salt)
    hook = create2_address(create2_deployer, bytes.fromhex(hook_salt[2:]), hook_hash)

    weth_is0 = int(weth, 16) < int(token, 16)
    c0, c1 = (weth, token) if weth_is0 else (token, weth)
    initial_tick = 92103 if weth_is0 else -92103

    helper = deploy("src/game/core/HouseLiquidity.sol:HouseLiquidity", manager, c0, c1, "3000", "60", hook)
    sqrt_price = call_uint(helper, "sqrtAt(int24)", initial_tick)
    pool_init = run(
        "cast", "calldata",
        "initialize((address,address,uint24,int24,address),uint160)",
        f"({c0},{c1},3000,60,{hook})", sqrt_price,
    ).strip()
    send_data(manager, pool_init)

    reward_verifier = deploy("src/RewardVerifier.sol:Groth16Verifier")
    print(f"[deploy] RewardVerifier = {reward_verifier}")
    season_impl = deploy(
        "src/game/core/GameV4.sol:GameV4",
        weth, token, hook, str(REFERENCE), reward_verifier, str(PRODUCTION * ETHER),
    )
    season_init = run(
        "cast", "calldata", "initialize(uint64,address,uint64,address)",
        str(player_id), player_addr, str(PHASE_DURATION), admin_addr,
    ).strip()
    season = deploy("src/game/GameProxy.sol:GameProxy", season_impl, season_init)
    season_driver = deploy("src/game/PhaseDriver.sol:PhaseDriver", season)
    send_to(season, "setDriver(address)", season_driver)
    send_to(hook, "setSeason(address)", season)

    # 初始余额：house 流动性、bots、manager 里的目标 WETH。
    send_to(token, "mint(address,uint256)", helper, str(TOKEN_RESERVE * ETHER))
    bot_driver = deploy(
        "src/game/core/Bots.sol:BotDriver",
        manager, c0, c1, "3000", "60", hook, weth, token, str(REFERENCE),
    )
    arb = call_addr(bot_driver, "arb()(address)")
    sandwich = call_addr(bot_driver, "sandwich()(address)")
    lp = call_addr(bot_driver, "lp()(address)")
    for bot in (arb, sandwich, lp):
        send_to(token, "mint(address,uint256)", bot, str(ARB_TOKEN * ETHER))

    total_weth = POOL_WETH + HOUSE_WETH + ARB_WETH + SANDWICH_WETH + LP_WETH
    run("cast", "send", weth, "deposit()", "--value", f"{total_weth}ether",
        "--legacy", "--rpc-url", rpc, "--private-key", admin_pk)
    send_to(weth, "transfer(address,uint256)", manager, str(POOL_WETH * ETHER))
    send_to(weth, "transfer(address,uint256)", helper, str(HOUSE_WETH * ETHER))
    send_to(weth, "transfer(address,uint256)", arb, str(ARB_WETH * ETHER))
    send_to(weth, "transfer(address,uint256)", sandwich, str(SANDWICH_WETH * ETHER))
    send_to(weth, "transfer(address,uint256)", lp, str(LP_WETH * ETHER))
    send_to(helper, "add(int128)", str(HOUSE_LIQ))

    send_to(token, "setMinter(address)", season)
    send_to(nft, "setMinter(address)", vault)

    # 玩家自己的交易辅助合约：owner = 玩家，由玩家私钥部署。
    player_pk = os.environ.get("PLAYER_PRIVATE_KEY", "")
    player_bot = ""
    if player_pk:
        player_bot = deploy(
            "src/game/core/PlayerBot.sol:PlayerBot",
            manager, c0, c1, "3000", "60", hook, weth, token,
            private_key=player_pk,
        )
        print(f"[deploy] playerBot={player_bot} (owner={player_addr})")

    print(f"[deploy] official PoolManager={manager} houseHook={hook} helper={helper}")

    config = {
        "rpcUrl": "/rpc",
        "chainId": chain_id,
        "contract": address,
        "game": season,
        "poolManager": manager,
        "hook": hook,
        "playerBot": player_bot,
        "botDriver": bot_driver,
        "phaseDriver": season_driver,
        "token": token,
        "weth": weth,
        "flagNft": nft,
        "flagVault": vault,
        "flagTokenId": 1,
        "flagPrice": str(int(PRIZE_WETH * ETHER)),
        "reference": str(REFERENCE),
        "initialTick": initial_tick,
        "currency0": c0,
        "currency1": c1,
        "fee": 3000,
        "tickSpacing": 60,
        # 十进制字符串：playerId 是 64 位整数，JS 的 JSON.parse 会丢精度
        "playerId": str(player_id),
        "playerAddress": player_addr,
        "playerPrivateKey": os.environ.get("PLAYER_PRIVATE_KEY", "$PLAYER_KEY"),
    }
    # 服务端只发 apps/web/dist；实例配置也写在这一份里。
    if not os.path.isdir(DIST):
        sys.exit(f"[deploy] 缺少前端运行副本 {DIST}：先构建 apps/web")
    with open(os.path.join(DIST, "config.json"), "w", encoding="utf-8") as f:
        json.dump(config, f, indent=2, ensure_ascii=False)
    print("[deploy] 已写出 apps/web/dist/config.json")


if __name__ == "__main__":
    main()
