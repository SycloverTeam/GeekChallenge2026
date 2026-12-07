#!/usr/bin/env python3
"""校验 data/recipe.lock.json 与仓库里的文件一致。

默认（全量）：
  1. 每个锁定文件的 keccak256 与锁文件一致；
  2. 校验 fixtures（含证明夹具，只在本地/出题环境）。

--runtime：
  只查文件哈希，跳过 fixtures。供部署时使用，
  因为运行时镜像里不允许带测试夹具。
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from locklib import keccak256  # noqa: E402

DEFAULT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def iter_entries(lock):
    yield "recipe", lock["recipe"]
    yield "circuit", lock["circuit"]
    for key in ("wasm", "zkey"):
        yield f"zkArtifacts.{key}", lock["zkArtifacts"][key]
    yield "rewardCircuit", lock["rewardCircuit"]
    for key in ("wasm", "zkey"):
        yield f"rewardArtifacts.{key}", lock["rewardArtifacts"][key]
    for key in ("receipt", "verifier", "rewardVerifier"):
        yield f"contracts.{key}", lock["contracts"][key]
    for key in lock.get("fixtures", {}):
        yield f"fixtures.{key}", lock["fixtures"][key]


def check_files(root, lock, runtime):
    failures = []
    for label, entry in iter_entries(lock):
        if runtime and label.startswith("fixtures."):
            continue
        path = os.path.join(root, entry["path"])
        if not os.path.exists(path):
            failures.append(f"{label}: 缺文件 {entry['path']}")
            continue
        with open(path, "rb") as f:
            actual = "0x" + keccak256(f.read()).hex()
        expected = entry["keccak256"]
        if actual != expected:
            failures.append(
                f"{label}: 哈希不匹配 {entry['path']} expected={expected} actual={actual}"
            )
    return failures


def read_stamp(path, prefix, limit=80):
    try:
        with open(path, encoding="utf-8") as f:
            for _ in range(limit):
                line = f.readline()
                if not line:
                    break
                if line.startswith(prefix):
                    return line.split(":", 1)[1].strip()
    except OSError:
        return None
    return None


def read_recipe_stamp(path, limit=80):
    return read_stamp(path, "// recipe-keccak256:", limit)


def check_stamps(root, recipe_hash, modifiers_hash):
    """circuit 与 verifier 必须内嵌当前 recipe 的 keccak。

    只比对锁文件哈希不够：改 recipe 后直接 update-lock，
    旧 circuit/verifier 会被“洗白”成合法。内嵌 stamp 把这条路堵死。
    """
    failures = []
    for label, rel in (
        ("circuit", "packages/zk/circuits/production.circom"),
        ("contracts.verifier", "packages/contracts/src/deprecated/Groth16Verifier.sol"),
    ):
        actual = read_recipe_stamp(os.path.join(root, rel))
        if actual != recipe_hash:
            failures.append(
                f"{label}: recipe stamp 不匹配 {rel} expected={recipe_hash} actual={actual}"
            )

    for label, rel in (
        ("rewardCircuit", "packages/zk/circuits/reward.circom"),
        ("contracts.rewardVerifier", "packages/contracts/src/RewardVerifier.sol"),
    ):
        path = os.path.join(root, rel)
        actual_recipe = read_stamp(path, "// recipe-keccak256:")
        actual_mods = read_stamp(path, "// modifiers-keccak256:")
        if actual_recipe != recipe_hash:
            failures.append(
                f"{label}: recipe stamp 不匹配 {rel} expected={recipe_hash} actual={actual_recipe}"
            )
        if actual_mods != modifiers_hash:
            failures.append(
                f"{label}: modifiers stamp 不匹配 {rel} expected={modifiers_hash} actual={actual_mods}"
            )
    return failures


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runtime", action="store_true", help="只查文件哈希，跳过 fixtures")
    ap.add_argument("--root", default=DEFAULT_ROOT)
    ap.add_argument("--lock", default=None)
    args = ap.parse_args()

    root = os.path.abspath(args.root)
    lock_path = args.lock or os.path.join(root, "data", "recipe.lock.json")

    try:
        with open(lock_path, encoding="utf-8") as f:
            lock = json.load(f)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"[lock] FAIL 读不到锁文件 {lock_path}: {exc}", file=sys.stderr)
        return 1

    try:
        with open(os.path.join(root, "data", "recipe.json"), "rb") as f:
            recipe_hash = "0x" + keccak256(f.read()).hex()
        with open(os.path.join(root, "data", "modifiers.json"), "rb") as f:
            modifiers_hash = "0x" + keccak256(f.read()).hex()
    except OSError as exc:
        print(f"[lock] FAIL 读不到 recipe/modifiers: {exc}", file=sys.stderr)
        return 1

    failures = check_files(root, lock, args.runtime)
    failures += check_stamps(root, recipe_hash, modifiers_hash)

    if failures:
        for item in failures:
            print(f"[lock] FAIL {item}", file=sys.stderr)
        return 1

    mode = "runtime" if args.runtime else "full"
    print(f"[lock] OK ({mode})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
