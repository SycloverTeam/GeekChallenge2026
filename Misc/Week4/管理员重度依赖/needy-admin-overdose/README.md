# Needy Admin Overdose

## 目录

```text
apps/
  web/         前端（React 19 + TypeScript；Vite dev；生产 esbuild + 混淆）
  api/         Python 服务（静态文件 + RPC 白名单 + /flag 门）
packages/
  contracts/   Foundry 合约包
  zk/          circom 电路与锁定的 wasm/zkey 产物
data/          modifiers.json、recipe.json、recipe.lock.json
infra/         Dockerfile、entrypoint.sh、compose.yaml
tools/         部署与哈希锁校验脚本
```

## 启动方式

### Docker 启动（推荐）

```bash
docker build -f infra/Dockerfile -t geek2026:local .
docker run --rm -p 8080:8080 \
  -e FLAG='flag{local}' \
  -e UUID=11111111-1111-1111-1111-111111111111 \
  -e CHALLENGE_ID=geek2026-local \
  geek2026:local
```

启动后浏览器访问 <http://127.0.0.1:8080/>。

### 本地启动

前置依赖：Node 22+、pnpm、Foundry（`forge` / `anvil` / `cast`）、Python 3.10+。

1. 安装依赖并构建：

```bash
pnpm install
python3 -m pip install 'eth-hash[pycryptodome]'
pnpm --filter @needy/contracts build
pnpm --filter @needy/web build
python3 tools/check-lock.py --runtime
```

2. 启动本地实例：

```bash
SKIP_WEB_BUILD=1 PORT=8080 FLAG='flag{local}' \
  UUID=11111111-1111-1111-1111-111111111111 \
  CHALLENGE_ID=geek2026-local \
  bash infra/entrypoint.sh
```

启动后浏览器访问 <http://127.0.0.1:8080/>。
