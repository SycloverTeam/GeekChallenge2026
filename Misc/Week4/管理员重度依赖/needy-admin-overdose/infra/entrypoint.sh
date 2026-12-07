#!/usr/bin/env bash
# 容器入口：起链 → 部署 → 下线管理员 → 起对外服务。
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
RPC="http://127.0.0.1:8545"
PORT="${PORT:-8080}"

if [ -z "${FLAG:-}" ]; then
  echo "[entry] 警告：未注入 FLAG，/flag 只会返回空字符串" >&2
fi

# 玩家编号 = uint64(keccak256(uuid ‖ challengeId))
PLAYER_ID="${PLAYER_ID:-$(python3 - <<'PY'
import os, subprocess
seed = os.environ.get("UUID", "") + os.environ.get("CHALLENGE_ID", "")
out = subprocess.run(["cast", "keccak", seed], capture_output=True, text=True).stdout.strip()
print(int(out[:18], 16) if out.startswith("0x") else 0)
PY
)}"

# 玩家账户 = anvil 默认助记词的 1 号账户；私钥是公开的，CTF 惯例直接交底
PLAYER_ADDRESS="${PLAYER_ADDRESS:-0x70997970C51812dc3A010C7d01b50e0d17dc79C8}"
PLAYER_PRIVATE_KEY="${PLAYER_PRIVATE_KEY:-0x59c6995e998f97a5a0044966f0945389dc9e86dae88c7a8412f4603b6b78690d}"
DEV0_PRIVATE_KEY="0xac0974bec39a17e36ba4a6b4d238ff944bacb478cbed5efcae784d7bf4f2ff80"

# 管理员用随机私钥，且**不来自 anvil 的默认助记词**——否则玩家可以直接用公开的开发私钥当管理员。
# 它只在启动期间存在，部署完即从环境里抹掉：题设里的“管理员已下线”就是这个意思。
ADMIN_PRIVATE_KEY="0x$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
ADMIN_ADDRESS="$(cast wallet address --private-key "$ADMIN_PRIVATE_KEY")"

echo "[entry] 启动 anvil…"
anvil --host 127.0.0.1 --port 8545 --silent &
ANVIL_PID=$!
trap 'kill "$ANVIL_PID" 2>/dev/null || true' EXIT

for _ in $(seq 1 60); do
  cast block-number --rpc-url "$RPC" >/dev/null 2>&1 && break
  sleep 0.2
done

echo "[entry] 给管理员充值 ($ADMIN_ADDRESS) 并部署…"
cast send "$ADMIN_ADDRESS" --value 3000ether --rpc-url "$RPC" --private-key "$DEV0_PRIVATE_KEY" >/dev/null

cd "$ROOT"
# 前端运行副本：镜像内已预构建（SKIP_WEB_BUILD=1，dist 已固化）；
# 在宿主机直接跑时现场构建（源资产已是 tracked，只需要混淆）。
if [ "${SKIP_WEB_BUILD:-0}" != "1" ]; then
  if [ ! -f apps/web/scripts/build.mjs ]; then
    echo "[entry] 缺前端构建脚本；本镜像已固化 apps/web/dist，请用 SKIP_WEB_BUILD=1 运行" >&2
    exit 1
  fi
  node apps/web/scripts/build.mjs
fi

ADMIN_PRIVATE_KEY="$ADMIN_PRIVATE_KEY" \
PLAYER_ID="$PLAYER_ID" \
PLAYER_ADDRESS="$PLAYER_ADDRESS" \
PLAYER_PRIVATE_KEY="$PLAYER_PRIVATE_KEY" \
RPC_URL="$RPC" \
python3 tools/deploy.py

# 管理员下线：私钥不再存在于环境里
unset ADMIN_PRIVATE_KEY ADMIN_ADDRESS

# 玩家私钥是公开的开发密钥（CTF 惯例）：提交与 /flag 签名都用它
export PLAYER_PRIVATE_KEY
export PLAYER_ADDRESS
export PLAYER_ID
read_cfg() { python3 -c "import json; print(json.load(open('apps/web/dist/config.json')).get('$1',''))"; }
export CONTRACT="$(read_cfg contract)"
export GAME="$(read_cfg game)"
export MARKET="$(read_cfg market)"
export FLAG_NFT="$(read_cfg flagNft)"
export FLAG_VAULT="$(read_cfg flagVault)"
export TOKEN="$(read_cfg token)"
export WETH="$(read_cfg weth)"
export FLAG_TOKEN_ID="$(read_cfg flagTokenId)"
export POOL_MANAGER="$(read_cfg poolManager)"
export HOOK="$(read_cfg hook)"
export PLAYER_BOT="$(read_cfg playerBot)"
export BOT_DRIVER="$(read_cfg botDriver)"
export PHASE_DRIVER="$(read_cfg phaseDriver)"
export FLAG_PRICE="$(read_cfg flagPrice)"
export INSTANCE_ID="${INSTANCE_ID:-geek2026}"
export PORT

echo "[entry] 就绪：编号 $PLAYER_ID ／ 玩家地址 $PLAYER_ADDRESS"
echo "[entry] 对外端口 $PORT（静态前端 + /rpc + /nonce + /flag）"
PYTHONPATH=apps/api/src python3 -m needy_api.main
