"""把 cast 子进程封装成可复用的最小服务。"""

import json
import subprocess


def signature_matches(address: str, message: str, signature: str) -> bool:
    """用 cast 做 EIP-191 验签（不自己实现密码学）。"""
    proc = subprocess.run(
        ["cast", "wallet", "verify", "--address", address, message, signature],
        capture_output=True, text=True,
    )
    return proc.returncode == 0


def sign_message(private_key: str, message: str) -> str:
    proc = subprocess.run(
        ["cast", "wallet", "sign", "--private-key", private_key, message],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip()[:400])
    return proc.stdout.strip()


def send_calldata(rpc: str, contract: str, private_key: str, data: str) -> dict:
    proc = subprocess.run(
        ["cast", "send", contract, data, "--legacy", "--json",
         "--rpc-url", rpc, "--private-key", private_key],
        capture_output=True, text=True,
    )
    if proc.returncode != 0:
        raise RuntimeError((proc.stderr or proc.stdout).strip()[:400])
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError:
        return {"raw": proc.stdout.strip()}
