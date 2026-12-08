#!/usr/bin/env python3
"""week1 / O 与 0 的夏日密语  —  solver

chal.c 是一个被改过的 RC4：
  * key 由 8 个函数用 xor / or / and-with-0 拼出来 -> 13 37 DE AD BE EF C0 DE
  * KSA: j 初值 0x42，累加时额外 + 0x9E
  * PRGA: j 累加时额外 + i，取 keystream 的下标额外 + 0x37
  * 正式加密前先空转 8 轮 PRGA
  * 明文长度被限定为 40 (0b101000)
"""

KEY_FUNCS = [0x31 ^ 0x22, 0x55 ^ 0x62, 0x88 ^ 0x56, 0xCC ^ 0x61,
             0xEE ^ 0x50, 0x99 ^ 0x76, 0x80 ^ 0x40, 0x88 ^ 0x56]
KEY = bytes(KEY_FUNCS)

CIPHER = bytes([
    0x5e, 0x5d, 0x7f, 0xc7, 0x21, 0x26, 0x94, 0x07, 0xe1, 0x1a,
    0xc0, 0x9f, 0xab, 0x64, 0xfc, 0x15, 0x30, 0xe3, 0xbb, 0x52,
    0xd2, 0xec, 0xb4, 0x90, 0x78, 0x19, 0x5f, 0xfe, 0x9b, 0x1f,
    0x43, 0x86, 0xd0, 0x83, 0x16, 0x51, 0x21, 0x18, 0xd7, 0xce,
])


def ksa(key):
    """j 从 0x42 起步，每轮额外加 0x9E。"""
    S = list(range(256))
    j = 0x42
    for i in range(256):
        j = (j + S[i] + key[i % len(key)] + 0x9E) & 0xFF
        S[i], S[j] = S[j], S[i]
    return S


def prga(S, i, j):
    """j += S[i] + i ；输出下标 = (S[i] + S[j] + 0x37)。"""
    i = (i + 1) & 0xFF
    j = (j + S[i] + i) & 0xFF
    S[i], S[j] = S[j], S[i]
    return S[(S[i] + S[j] + 0x37) & 0xFF], i, j


def main():
    S = ksa(KEY)
    i, j = 0, 0x1D
    for _ in range(8):          # 空转 8 轮
        _, i, j = prga(S, i, j)

    out = bytearray()
    for b in CIPHER:
        k, i, j = prga(S, i, j)
        out.append(b ^ k)
    print(out.decode())


if __name__ == "__main__":
    main()
