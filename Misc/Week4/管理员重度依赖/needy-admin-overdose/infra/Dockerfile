# Geek2026 合约安全挑战容器（zk 版）。
#
# 构建（build context 是仓库根）：
#   docker build -f infra/Dockerfile -t geek2026:local .
#
# 多阶段：
#   builder —— 装依赖、编译合约、构建混淆前端；
#   runtime —— 只带部署与服务需要的文件；不含 ctf/、apps/web/src、tools/legacy/、测试夹具。
#
# 运行期与出证明都无需联网。
FROM ghcr.io/foundry-rs/foundry:v1.7.1 AS builder

USER root
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-pip ca-certificates curl gnupg \
 && curl -fsSL https://deb.nodesource.com/setup_22.x | bash - \
 && apt-get install -y --no-install-recommends nodejs \
 && rm -rf /var/lib/apt/lists/*
RUN corepack enable && corepack prepare pnpm@10.34.7 --activate

WORKDIR /build
COPY pnpm-workspace.yaml package.json pnpm-lock.yaml .npmrc ./
COPY apps/web/package.json apps/web/package.json
COPY packages/zk/package.json packages/zk/package.json
COPY packages/contracts/package.json packages/contracts/package.json
RUN pnpm install --frozen-lockfile

COPY . .
RUN pnpm --filter @needy/contracts build
RUN pnpm --filter @needy/web build

FROM ghcr.io/foundry-rs/foundry:v1.7.1 AS runtime

USER root
RUN apt-get update \
 && apt-get install -y --no-install-recommends python3 python3-pip ca-certificates \
 && rm -rf /var/lib/apt/lists/*
# check-lock --runtime 需要 keccak（不是 hashlib/SHA3）
ENV PIP_BREAK_SYSTEM_PACKAGES=1
RUN python3 -m pip install --no-cache-dir 'eth-hash[pycryptodome]'

WORKDIR /challenge

# 带上 builder 已安装的 solc；运行期 forge create --offline 不再联网。
COPY --from=builder /root/.local/share/svm /root/.local/share/svm

# 运行时只保留部署与服务需要的文件。
COPY --from=builder /build/apps/api/src /challenge/apps/api/src
COPY --from=builder /build/apps/web/dist /challenge/apps/web/dist
COPY --from=builder /build/packages/contracts/src /challenge/packages/contracts/src
COPY --from=builder /build/packages/contracts/out /challenge/packages/contracts/out
COPY --from=builder /build/packages/contracts/foundry.toml /challenge/packages/contracts/foundry.toml
COPY --from=builder /build/packages/zk/artifacts /challenge/packages/zk/artifacts
COPY --from=builder /build/packages/zk/circuits /challenge/packages/zk/circuits
COPY --from=builder /build/data/recipe.json /challenge/data/recipe.json
COPY --from=builder /build/data/modifiers.json /challenge/data/modifiers.json
COPY --from=builder /build/data/recipe.lock.json /challenge/data/recipe.lock.json
COPY --from=builder /build/infra /challenge/infra
COPY --from=builder /build/tools/deploy.py /challenge/tools/deploy.py
COPY --from=builder /build/tools/check-lock.py /challenge/tools/check-lock.py
COPY --from=builder /build/tools/locklib.py /challenge/tools/locklib.py
COPY --from=builder /build/tools/sanitize_image.py /challenge/tools/sanitize_image.py

RUN rm -f /challenge/infra/Dockerfile /challenge/apps/web/dist/config.json \
 && chmod +x /challenge/infra/entrypoint.sh \
 && rm -f /challenge/packages/contracts/src/v4-official/CveProbe.sol \
 && find /challenge/packages/contracts/out -name '*.t.sol' -prune -exec rm -rf {} + \
 && python3 -c "from pathlib import Path; import shutil; out=Path('/challenge/packages/contracts/out'); keep={p.name for p in Path('/challenge/packages/contracts/src').rglob('*.sol')}; [shutil.rmtree(d) for d in out.iterdir() if d.is_dir() and d.name not in keep]" \
 && python3 /challenge/tools/sanitize_image.py \
 && rm -f /challenge/tools/sanitize_image.py

# dist 已固化进镜像，运行期不再重新构建前端
ENV SKIP_WEB_BUILD=1
ENV PORT=8080
EXPOSE 8080

# 平台注入：
#   必需  UUID + CHALLENGE_ID  —— 拼出玩家编号 PLAYER_ID = uint64(keccak256(uuid ‖ challengeId))
#   可选  INSTANCE_ID          —— 签名挑战前缀（默认 "geek2026"）
#   必需  FLAG                 —— 平台运行时注入（镜像里不写死）
#   可选  FLAG_GATE_URL        —— 默认 http://127.0.0.1:$PORT
ENTRYPOINT ["/challenge/infra/entrypoint.sh"]
