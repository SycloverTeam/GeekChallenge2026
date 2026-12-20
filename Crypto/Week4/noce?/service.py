#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
service.py —— 会员 token 服务（泄露版源码）

    python3 service.py        # 生成 tokens/ 和 vault.json

干了三件事：
    1. 用 AES-256 主密钥签发一批 JWE 会员 token（alg=dir, enc=A256GCM）
    2. IV 由「节点 id + 计数器」拼出来，而计数器每次重启都归零
    3. 用主密钥派生出的「保险箱密钥」加密一段机密

注意：
    * 主密钥在 secret.py 里，没给你
    * 每个 token 的 claims 都是**加密**的，你没有明文
    * 保险箱密钥 = HKDF-SHA256(ikm=H, salt=b"", info=b"kgm-vault-v1")
      其中 H 是 token 那把 AES 密钥对应的 GHASH 子密钥 H = AES_K(0^128)
"""
import base64
import hashlib
import json
import os

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

from secret import K

VAULT_INFO = b"kgm-vault-v1"
VAULT_AAD = b"kgm-vault"

# ---- IV 生成：节点 id || 32 位计数器 ----
# TODO(ops): 计数器现在是进程内变量，重启会归零。
#             先这么上线，回头再改成持久化。
NODE_ID = hashlib.sha256(b"kgm-token-node-7").digest()[:8]


def make_iv(counter):
    return NODE_ID + counter.to_bytes(4, "big")


# ---- AES / GCM ----
def aes_block(key, block):
    c = Cipher(algorithms.AES(key), modes.ECB()).encryptor()
    return c.update(block) + c.finalize()


def b64u(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def jwe(claims, iv):
    """紧凑序列化：header.key.iv.ciphertext.tag"""
    header = {"alg": "dir", "enc": "A256GCM", "kid": "node7"}
    pt = json.dumps(claims, separators=(",", ":")).encode()
    blob = AESGCM(K).encrypt(iv, pt, b64u(json.dumps(header, separators=(",", ":")).encode()).encode())
    ct, tag = blob[:-16], blob[-16:]
    return ".".join([
        b64u(json.dumps(header, separators=(",", ":")).encode()),
        "",                      # alg=dir，没有 encrypted_key
        b64u(iv),
        b64u(ct),
        b64u(tag),
    ])


ACCOUNTS = "accounts.json"      # ⚠️ 这个文件没随源码泄漏，账号数据自己想办法


def load_accounts():
    with open(ACCOUNTS) as f:
        return [(a["uid"], a["role"], a["plan"], a["exp"]) for a in json.load(f)]


def main():
    os.makedirs("tokens", exist_ok=True)

    # ⚠️ 计数器从 0 开始，而且这一批 token 是在同一次启动里签的 —— 所以 IV 全一样
    for i, (uid, role, plan, exp) in enumerate(load_accounts()):
        claims = {"uid": uid, "role": role, "plan": plan, "exp": exp}
        tok = jwe(claims, make_iv(0))
        open(os.path.join("tokens", f"token_{i:02d}.jwe"), "w").write(tok + "\n")

    # ---- 保险箱 ----
    h_bytes = aes_block(K, b"\x00" * 16)
    vault_key = HKDF(algorithm=hashes.SHA256(), length=32, salt=b"",
                     info=VAULT_INFO).derive(h_bytes)
    from secret import FLAG
    vaul_iv = bytes.fromhex("00112233445566778899aabb")
    sealed = AESGCM(vault_key).encrypt(vaul_iv, FLAG.encode(), VAULT_AAD)
    json.dump({
        "iv": vaul_iv.hex(),
        "aad": VAULT_AAD.decode(),
        "ct": sealed[:-16].hex(),
        "tag": sealed[-16:].hex(),
        "kdf": "HKDF-SHA256(ikm=H, salt=b'', info=b'kgm-vault-v1') -> 32 bytes",
    }, open("vault.json", "w"), indent=2)

    print(f"[+] tokens/ 已生成 {len(load_accounts())} 个 token（IV 全部 = {make_iv(0).hex()}）")
    print("[+] vault.json 已生成")


if __name__ == "__main__":
    main()
