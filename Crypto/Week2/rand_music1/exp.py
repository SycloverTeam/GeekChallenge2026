#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
exp.py —— 从 known.txt/known.enc 恢复 LFSR 递推式，解密 flag.enc

1. 已知明文 ^ 密文 → 前 2048 字节 keystream
2. 按 MSB-first 拆 bit → 16384 bit
3. Berlekamp–Massey 求最短线性递推（阶数 L = 64）
4. 用递推预测整段 keystream，解出 recovered.mp3
"""
import hashlib
import time


def berlekamp_massey(seq):
    C, B, L, m = [1], [1], 0, 1
    for i in range(len(seq)):
        d = seq[i]
        for j in range(1, L + 1):
            d ^= C[j] & seq[i - j]
        if d == 0:
            m += 1
        else:
            T = C[:]
            if len(C) < len(B) + m:
                C += [0] * (len(B) + m - len(C))
            for j in range(len(B)):
                C[j + m] ^= B[j]
            if 2 * L <= i:
                L, B, m = i + 1 - L, T, 1
            else:
                m += 1
    return L, C[:L + 1]


def predict(hist, C, n):
    L = len(C) - 1
    mask = 0
    for j in range(1, L + 1):
        if C[j]:
            mask |= 1 << (j - 1)
    full = (1 << L) - 1
    h = 0
    for b in hist:
        h = ((h << 1) | b) & full
    out = list(hist)
    for _ in range(n - len(hist)):
        nb = (h & mask).bit_count() & 1
        out.append(nb)
        h = ((h << 1) | nb) & full
    return out


def to_bits(data):
    return [(b >> k) & 1 for b in data for k in range(7, -1, -1)]


def to_bytes(bits, n):
    out = bytearray()
    for i in range(n):
        v = 0
        for k in range(8):
            v = (v << 1) | bits[i * 8 + k]
        out.append(v)
    return bytes(out)


def main():
    t0 = time.time()
    known_pt = open("known.txt", "rb").read()
    known_ct = open("known.enc", "rb").read()
    flag_ct = open("flag.enc", "rb").read()

    bits = to_bits(bytes(a ^ b for a, b in zip(known_pt, known_ct)))
    L, C = berlekamp_massey(bits)
    print(f"[*] 已知 keystream {len(bits)} bit，BM 阶数 L = {L}")

    pred = predict(bits[:128], C, len(flag_ct) * 8)
    pt = bytes(a ^ b for a, b in zip(flag_ct, to_bytes(pred, len(flag_ct))))
    open("recovered.mp3", "wb").write(pt)

    ok = pt[:3] == b"ID3" or (pt[0] == 0xFF and (pt[1] & 0xE0) == 0xE0)
    print(f"[*] 明文 {len(pt)} B，MP3 头校验 {'通过' if ok else '失败'}，耗时 {time.time() - t0:.2f}s")
    print(f"[*] sha256: {hashlib.sha256(pt).hexdigest()}")
    print("[+] 已写出 recovered.mp3 —— 直接播放即可")


if __name__ == "__main__":
    main()
