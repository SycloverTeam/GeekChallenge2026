#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
exp.py —— 从 known.txt/known.enc 恢复 LCG 参数，解密 flag.enc

1. 已知明文 ^ 密文 → 前 2048 字节 keystream
2. 按 PERM 反置换 → 512 个连续 32-bit LCG 输出
3. 差分 d[i+1] = A·d[i] (mod M) ⇒ M | d[i+1]·d[i-1] - d[i]²，取 gcd
4. 从最后一个观测字续推，重建 keystream，解密全文
"""
import re
import time
from math import gcd

FRAME_BYTES = 32
FRAME_WORDS = FRAME_BYTES // 4
PERM = [23, 18, 30, 31, 5, 24, 10, 12,
        20, 11, 9, 26, 6, 22, 3, 13,
        28, 14, 1, 8, 29, 25, 27, 19,
        15, 7, 21, 2, 0, 16, 17, 4]


def xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))


def observe_words(known_pt, known_ct):
    ks = xor(known_pt, known_ct)
    words = []
    for f in range(len(ks) // FRAME_BYTES):
        frame = ks[f * FRAME_BYTES:(f + 1) * FRAME_BYTES]
        orig = bytearray(FRAME_BYTES)
        for i in range(FRAME_BYTES):
            orig[PERM[i]] = frame[i]        # 反置换
        for j in range(FRAME_WORDS):
            words.append(int.from_bytes(orig[j * 4:j * 4 + 4], "big"))
    return words


def recover(words):
    d = [words[i + 1] - words[i] for i in range(len(words) - 1)]
    M = 0
    for i in range(1, len(d) - 1):
        M = gcd(M, d[i + 1] * d[i - 1] - d[i] * d[i])
    A = d[1] * pow(d[0], -1, M) % M
    C = (words[1] - A * words[0]) % M

    s = words[0]                            # 自校验
    for w in words[1:]:
        s = (A * s + C) % M
        if s != w:
            raise SystemExit("[!] 校验失败：M 可能取到了倍数")
    return M, A, C


def rebuild(M, A, C, words, nbytes):
    ws, s = list(words), words[-1]
    while len(ws) * 4 < nbytes + FRAME_BYTES:
        s = (A * s + C) % M
        ws.append(s)
    out = bytearray()
    for f in range((nbytes + FRAME_BYTES - 1) // FRAME_BYTES):
        frame = b"".join(ws[f * FRAME_WORDS + j].to_bytes(4, "big")
                         for j in range(FRAME_WORDS))
        out += bytes(frame[PERM[i]] for i in range(FRAME_BYTES))
    return bytes(out[:nbytes])


def main():
    t0 = time.time()
    known_pt = open("known.txt", "rb").read()
    known_ct = open("known.enc", "rb").read()
    flag_ct = open("flag.enc", "rb").read()

    words = observe_words(known_pt, known_ct)
    M, A, C = recover(words)
    print(f"[*] M = {M} (0x{M:x})")
    print(f"[*] A = {A} (0x{A:x})")
    print(f"[*] C = {C} (0x{C:x})")
    print(f"[*] 观测到 {len(words)} 个连续 LCG 输出")

    pt = xor(flag_ct, rebuild(M, A, C, words, len(flag_ct)))
    open("recovered.png", "wb").write(pt)
    if pt[:8] != b"\x89PNG\r\n\x1a\n":
        raise SystemExit("[!] 解出来不是 PNG")

    m = re.search(rb"flag\{[^}]*\}", pt)
    print(f"[*] 耗时 {time.time() - t0:.2f}s")
    print(f"[+] FLAG: {m.group(0).decode() if m else '(见 recovered.png)'}")


if __name__ == "__main__":
    main()
