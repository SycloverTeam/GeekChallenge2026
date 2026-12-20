#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
exp.py —— LWE 样本格攻击：利用 flag 是 ASCII（短向量）恢复 s

构造 Kannan 嵌入:
    L = { (x, A·x + q·z + t·b, t) }
目标短向量 (s, -e, -1)，‖(s,-e)‖ ≈ 8.8e6 < GH ≈ 1.05e7。
比值 0.84 贴近临界：LLL / BKZ-20 不够，需要 BKZ-30。
"""
import json
import math
import time

from fpylll import BKZ, IntegerMatrix, LLL


def try_block(q, n, m, A, b, block):
    dim = n + m + 1
    B = IntegerMatrix(dim, dim)
    for i in range(n):
        B[i, i] = 1
        for r in range(m):
            B[i, n + r] = A[r][i]
    for r in range(m):
        B[n + r, n + r] = q
    for r in range(m):
        B[n + m, n + r] = b[r]
    B[n + m, n + m] = 1

    t0 = time.time()
    LLL.reduction(B)
    if block:
        BKZ.reduction(B, BKZ.Param(block_size=block))
    dt = time.time() - t0

    for row in range(dim):
        if abs(B[row, dim - 1]) != 1:
            continue
        for sign in (1, -1):
            cand = [(sign * B[row, i]) % q for i in range(n)]
            if all(32 <= c < 127 for c in cand):
                return "".join(map(chr, cand)), dt
    return None, dt


def main():
    d = json.load(open("data.json"))
    q, n, m, A, b = d["q"], d["n"], d["m"], d["A"], d["b"]
    dim = n + m + 1
    gh = math.sqrt(dim / (2 * math.pi * math.e)) * q ** (m / dim)
    print(f"[*] q={q} n={n} m={m} E={d.get('E', '?')}")
    print(f"[*] 格维度 {dim}，Gaussian heuristic ≈ {gh:.3e}")

    for block in (0, 20, 30, 40, 50):
        label = "LLL" if block == 0 else f"BKZ-{block}"
        got, dt = try_block(q, n, m, A, b, block)
        if got:
            print(f"[+] {label} 成功（{dt:.2f}s）")
            print(f"[+] FLAG: {got}")
            return 0
        print(f"[-] {label} 失败（{dt:.2f}s），加大 block size…")

    print("[!] 都没找到 —— 参数太硬，需要更高 block size")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
