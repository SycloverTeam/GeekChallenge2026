#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
exp.py —— GCM IV 重用：tag 差分 → 求 GHASH 子密钥 H → HKDF 打开 vault

1. 所有 JWE token 共用同一 IV ⇒ 同一 J0 ⇒ E_K(J0) 相同
2. tag_i = E_K(J0) ⊕ GHASH_H(AAD, C_i)，两两相减消掉 E_K(J0)
3. 得到关于 H 的多项式方程（GF(2^128)）；两方程做 gcd 即可得到 H
4. vault_key = HKDF-SHA256(H, info=b"kgm-vault-v1") → 解出 flag
"""
import base64
import glob
import json

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

# ---------------- GF(2^128)（GCM 镜像表示） ----------------
ZERO = 0
ONE = 1 << 127
R = 0xE1 << 120


def gf_mul(x, y):
    z, v = 0, x
    for i in range(128):
        if (y >> (127 - i)) & 1:
            z ^= v
        v = (v >> 1) ^ R if v & 1 else v >> 1
    return z


def gf_pow(x, e):
    r = ONE
    while e:
        if e & 1:
            r = gf_mul(r, x)
        x = gf_mul(x, x)
        e >>= 1
    return r


def gf_inv(x):
    return gf_pow(x, (1 << 128) - 2)


# ---------------- 多项式（系数为域元素，下标=次数） ----------------
def p_trim(p):
    while len(p) > 1 and p[-1] == ZERO:
        p.pop()
    return p


def p_deg(p):
    return len(p_trim(p)) - 1


def p_add(a, b):
    n = max(len(a), len(b))
    out = [ZERO] * n
    for i in range(n):
        out[i] = (a[i] if i < len(a) else ZERO) ^ (b[i] if i < len(b) else ZERO)
    return p_trim(out)


def p_mul(a, b):
    if a == [ZERO] or b == [ZERO]:
        return [ZERO]
    out = [ZERO] * (len(a) + len(b) - 1)
    for i, ai in enumerate(a):
        if ai == ZERO:
            continue
        for j, bj in enumerate(b):
            if bj:
                out[i + j] ^= gf_mul(ai, bj)
    return p_trim(out)


def p_divmod(a, b):
    a, b = p_trim(a[:]), p_trim(b[:])
    db = p_deg(b)
    inv_lc = gf_inv(b[db])
    q = [ZERO] * max(1, p_deg(a) - db + 1)
    while p_deg(a) >= db and a != [ZERO]:
        da = p_deg(a)
        f = gf_mul(a[da], inv_lc)
        sh = da - db
        q[sh] ^= f
        for i in range(db + 1):
            a[sh + i] ^= gf_mul(f, b[i])
        p_trim(a)
    return p_trim(q), p_trim(a)


def p_gcd(a, b):
    a, b = p_trim(a[:]), p_trim(b[:])
    while b != [ZERO]:
        _, r = p_divmod(a, b)
        a, b = b, r
    d = p_deg(a)
    if a[d] != ONE:
        f = gf_inv(a[d])
        a = [gf_mul(c, f) for c in a]
    return p_trim(a)


# ---------------- GCM / JWE 工具 ----------------
def b64u_dec(s):
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def to_blocks(data):
    return [int.from_bytes(data[i:i + 16].ljust(16, b"\0"), "big")
            for i in range(0, len(data), 16)]


def ghash(H, aad, ct):
    y = 0
    for b in to_blocks(aad) + to_blocks(ct) + [(len(aad) * 8) << 64 | (len(ct) * 8)]:
        y = gf_mul(y ^ b, H)
    return y


def load_tokens():
    out = []
    for name in sorted(glob.glob("tokens/*.jwe")):
        parts = open(name).read().strip().split(".")
        out.append({
            "aad": parts[0].encode(),
            "iv": b64u_dec(parts[2]),
            "ct": b64u_dec(parts[3]),
            "tag": int.from_bytes(b64u_dec(parts[4]), "big"),
        })
    return out


def equation(t1, t2):
    """Δtag = Σ ΔC_j·H^(nc+2-j) ⊕ Δlen·H"""
    n_c = max(len(to_blocks(t1["ct"])), len(to_blocks(t2["ct"])))
    aad1, aad2 = t1["aad"], t2["aad"]
    n_aad = len(to_blocks(aad1))
    n_total = max(n_aad, len(to_blocks(aad2))) + n_c + 1

    dt = t1["tag"] ^ t2["tag"]
    f = [ZERO] * (n_total + 2)

    for j, (a, b) in enumerate(zip(to_blocks(aad1), to_blocks(aad2)), start=1):
        if a ^ b:
            f[n_total + 1 - j] ^= a ^ b
    for j, (a, b) in enumerate(zip(to_blocks(t1["ct"]), to_blocks(t2["ct"])), start=1):
        if a ^ b:
            f[n_c + 2 - j] ^= a ^ b
    l1 = (len(aad1) * 8) << 64 | (len(t1["ct"]) * 8)
    l2 = (len(aad2) * 8) << 64 | (len(t2["ct"]) * 8)
    if l1 ^ l2:
        f[1] ^= l1 ^ l2

    f[0] ^= dt
    return p_trim(f)


def main():
    toks = load_tokens()
    ivs = {t["iv"] for t in toks}
    print(f"[*] {len(toks)} 个 token，不同 IV 数 = {len(ivs)} → {list(ivs)[0].hex()}")
    if len(ivs) != 1:
        raise SystemExit("[!] IV 没有重用，攻击不成立")

    f1 = equation(toks[0], toks[1])
    f2 = equation(toks[0], toks[2])
    g = p_gcd(f1, f2)
    print(f"[*] 方程 {p_deg(f1)} 次，两方程 gcd 次数 = {p_deg(g)}")
    if p_deg(g) != 1:
        raise SystemExit("[!] gcd 不是一次因子")
    H = g[0]

    vals = {t["tag"] ^ ghash(H, t["aad"], t["ct"]) for t in toks}
    if len(vals) != 1:
        raise SystemExit("[!] E_K(J0) 一致性校验失败")
    print(f"[+] H = {H:032x}")

    vault = json.load(open("vault.json"))
    key = HKDF(algorithm=hashes.SHA256(), length=32, salt=b"",
               info=b"kgm-vault-v1").derive(H.to_bytes(16, "big"))
    sealed = bytes.fromhex(vault["ct"]) + bytes.fromhex(vault["tag"])
    pt = AESGCM(key).decrypt(bytes.fromhex(vault["iv"]), sealed, vault["aad"].encode())
    print(f"[+] FLAG: {pt.decode()}")


if __name__ == "__main__":
    main()
