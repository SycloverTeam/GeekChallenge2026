"""共享的 keccak / 链路描述 / Merkle 树纯函数。

`tools/check-lock.py` 与 `tools/legacy/build_roots.py` 共用这一份实现，
避免两套 Merkle 逻辑漂移。本模块不含任何攻击数据或测试夹具。
"""

import re

from eth_hash.auto import keccak

DEPTH = 12
SLOTS = 1 << DEPTH
ENV_MACHINE_RE = re.compile(r"^[A-Za-z0-9_.-]*$")

# (锁文件里的路径, 仓库相对路径, 是否进入 --runtime 模式)
LOCK_ENTRIES = [
    ("recipe", "data/recipe.json", True),
    ("circuit", "packages/zk/circuits/production.circom", True),
    ("zkArtifacts.wasm", "packages/zk/artifacts/production.wasm", True),
    ("zkArtifacts.zkey", "packages/zk/artifacts/prod_final.zkey", True),
    ("rewardCircuit", "packages/zk/circuits/reward.circom", True),
    ("rewardArtifacts.wasm", "packages/zk/artifacts/reward.wasm", True),
    ("rewardArtifacts.zkey", "packages/zk/artifacts/reward_final.zkey", True),
    ("contracts.receipt", "packages/contracts/src/deprecated/ProductionReceipt.sol", True),
    ("contracts.verifier", "packages/contracts/src/deprecated/Groth16Verifier.sol", True),
    ("contracts.rewardVerifier", "packages/contracts/src/RewardVerifier.sol", True),
    ("fixtures.zk", "packages/contracts/test/fixtures/ZkFixtures.sol", False),
]


def keccak256(data: bytes) -> bytes:
    return keccak(data)


def u32(v: int) -> bytes:
    return int(v).to_bytes(4, "big")


def leaf_hash(slot: int, blob: bytes) -> bytes:
    return keccak256(u32(slot) + blob)


def build_levels(leaves: list[bytes]) -> list[list[bytes]]:
    levels = [leaves]
    while len(levels[-1]) > 1:
        cur = levels[-1]
        levels.append([keccak256(cur[2 * i] + cur[2 * i + 1]) for i in range(len(cur) // 2)])
    return levels


def normalize(chain: dict) -> tuple[dict, dict]:
    """兼容 {inputs,outputs} 与早期的 {input,output,speed} 单进单出写法。"""
    ins, outs = chain.get("inputs"), chain.get("outputs")
    if ins is None and "input" in chain:
        ins = {chain["input"]: int(chain.get("speed", 1))}
    if outs is None and "output" in chain:
        outs = {chain["output"]: int(chain.get("speed", 1))}
    return ins or {}, outs or {}


def chain_ref(chain: dict, key: str) -> str:
    """env/machine 允许缺省、字符串，或 {item,name} 对象；item 进入哈希。"""
    value = chain.get(key)
    if value is None:
        return ""
    if isinstance(value, str):
        ref = value
    elif isinstance(value, dict):
        ref = value.get("item", "")
    else:
        raise ValueError(f"{key} 必须是字符串或 {{item,name}} 对象：{value!r}")
    if not isinstance(ref, str) or not ENV_MACHINE_RE.match(ref):
        raise ValueError(f"{key}.item 只允许 [A-Za-z0-9_.-]：{ref!r}")
    return ref


def chain_descriptor(chain: dict) -> bytes:
    """32 字节链路描述：env / machine / inputs / outputs 的确定性哈希。"""
    env = chain_ref(chain, "env")
    machine = chain_ref(chain, "machine")
    ins, outs = normalize(chain)

    def enc(group):
        return "|".join(f"{k}={int(v)}" for k, v in sorted(group.items()))

    body = f"env:{env}|machine:{machine}|in:{enc(ins)}|out:{enc(outs)}"
    return keccak256(body.encode())


def merkle_root(book: dict) -> bytes:
    chains = book["chains"]
    if not chains:
        raise ValueError("配方书里没有链路")
    blobs = [chain_descriptor(c) for c in chains]
    leaves = [leaf_hash(s, blobs[s % len(chains)]) for s in range(SLOTS)]
    return build_levels(leaves)[-1][0]
