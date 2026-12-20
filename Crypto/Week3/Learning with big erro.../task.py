#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import json
import random

from secret import flag

Q = 2 ** 31 - 1
E = 2 ** 21          # 噪声界：每个 e_i ∈ [-E, E]
M_EXTRA = 36         # 方程数比未知量多 36 个


def main():
    n = len(flag)
    m = n + M_EXTRA
    rnd = random.SystemRandom()

    A = [[rnd.randrange(Q) for _ in range(n)] for _ in range(m)]
    s = [ord(c) for c in flag]
    e = [rnd.randrange(-E, E + 1) for _ in range(m)]
    b = [(sum(A[i][j] * s[j] for j in range(n)) + e[i]) % Q for i in range(m)]

    with open("data.json", "w") as f:
        json.dump({"q": Q, "n": n, "m": m, "E": E, "A": A, "b": b}, f)

    print(f"[+] data.json 已生成：q={Q} n={n} m={m} E={E} (2^21)")


if __name__ == "__main__":
    main()
