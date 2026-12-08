# CRYPTO

[返回官方 Writeup 目录](README.md) · [返回仓库首页](../../README.md)


<a id="week-1"></a>

## WEEK1

<a id="challenge-1"></a>

### 哈基米与大狗嚼

同一key、固定nonce

```Plain Text
nonce = b"dormitory"
c1 = AES.new(key, AES.MODE_CTR, nonce=nonce).encrypt(romio)
c2 = AES.new(key, AES.MODE_CTR, nonce=nonce).encrypt(juliet)
```

计数器每次都从0起，key和nonce都没换，两段密钥流一模一样

```Plain Text
C1 = P1 xor KS
C2 = P2 xor KS
C1 xor C2 = P1 xor P2
```

Romio那段明文题面直接给了，117字节，不含Romio: 前缀，和c1等长

Juliet的密文89字节，比已知明文短，全程都能覆盖

```Plain Text
from pathlib import Path

known = "今晚宵禁后，老地方的喷泉边，我有话想跟你说。别让白猫的人发现，我会甩开黑犬的人".encode()
c1, c2 = [bytes.fromhex(l.split(" = ")[1]) for l in Path("week1/aes_ctr/attachment/output.txt").read_text().splitlines()]
print(bytes(a ^ b ^ c for a, b, c in zip(c1, c2, known)).decode())
```

<a id="challenge-7"></a>

### Quardratic Shadow

###### 分析

1\.`p` 是 256 bit 素数，且 `p = 2^256 - 617`，满足 `p ≡ 3 (mod 4)`。

当 `p ≡ 3 mod 4` 时，二次剩余的平方根有闭式解：

r = c^\(\(p\+1\)/4\) mod p ，且 r² ≡ c \(mod p\)

完全不需要 Tonelli–Shanks 的循环。

2\.先验证 `c` 确实是二次剩余：Euler 判据 `c^((p-1)/2) ≡ 1 (mod p)`。出题脚本在生成时就保证了这一点，但解题时验一下可以避免把「不是剩余」误判成跑错了。

3\.本题真正的"坑"是双解：`x` 与 `p - x` 的平方同为 `c`，从 `c`、`p` 无法区分二者。而密钥是 `sha256(str(x))` —— 用的是十进制字符串，所以两个根会派生出两把完全不同的密钥。必须两个都试，用 flag 格式（`SYC{` 前缀 \+ `}` 结尾 \+ 全 ASCII）过滤。

###### 代码

```Python
from sage.all import power_mod
from hashlib import sha256

p = 115792089237316195423570985008687907853269984665640564039457584007913129639319
c = 115099552378053773561600805027724127595796638481650476626999444767493861143197

ct = bytes.fromhex("a37cc37e731f166ebcfaf0e005858cb90c443de1cdc5c22ea390adc358dedc96c07ac56471130a")

if power_mod(c, (p - 1) // 2, p) != 1:
    raise ValueError("c is not a quadratic residue")

print("Euler criterion: quadratic residue")

assert p % 4 == 3
r1 = power_mod(c, (p + 1) // 4, p)
r2 = (-r1) % p

assert power_mod(r1, 2, p) == c
assert power_mod(r2, 2, p) == c

print("root 1 =", r1)
print("root 2 =", r2)

def decrypt(x):
    key = sha256(str(x).encode()).digest()
    return bytes(
        ct[i] ^^ key[i % len(key)]
        for i in range(len(ct))
    )

for x in [r1, r2]:
    plaintext = decrypt(x)

    print("x =", x)
    print("plaintext =", plaintext)

    if plaintext.startswith(b"SYC{") and plaintext.endswith(b"}"):
        try:
            plaintext.decode("ascii")
            print("FLAG =", plaintext.decode())
        except UnicodeDecodeError:
            pass

```

<a id="challenge-18"></a>

### Admit

标签为 T\(v\)=r\+Σs\_i v\_i\+\(Σv\_i\)^2 mod p，而所有合法票据满足 Σv\_i=1 mod p。

因此在合法输入集合上 T\(v\)=r\+1\+Σs\_i v\_i，是仿射函数。

不必恢复完整 s 和 r，恢复合法超平面上的标签变化规律即可伪造。

EXP:

```Python
#!/usr/bin/env python3
import argparse
import json
from pwn import context, remote

context.log_level = "error"

def choose_queries(target, p):
    # At most 4 structural + 8 target exclusions. Thirteen candidates suffice.
    for a in range(1, 14):
        base = [a] + [1] * 6 + [(-a - 5) % p]
        queries = [base]
        for i in range(7):
            v = base.copy()
            v[i] = (v[i] + 1) % p
            v[7] = (v[7] - 1) % p
            queries.append(v)
        if all(all(1 <= x < p for x in v) and sum(v) % p == 1
               and v != target for v in queries):
            return queries
    raise ValueError("cannot choose a legal affine basis")

def attack(host, port):
    with remote(host, port, timeout=10) as tube:
        def read():
            line = tube.recvline()
            if not line.endswith(b"\n") or len(line) > 4096:
                raise ValueError("truncated or oversized server response")
            return json.loads(line)

        def request(obj):
            tube.sendline(json.dumps(obj, separators=(",", ":")).encode())
            return read()

        hello = read()
        p, target = hello["p"], hello["target"]
        if p != (1 << 61) - 1 or len(target) != 8:
            raise ValueError("unexpected public parameters")
        queries = choose_queries(target, p)
        tags = [request({"op": "sign", "ticket": v})["tag"] for v in queries]
        # Quadratic term and offset cancel in these balanced differences.
        diff = [(t - tags[0]) % p for t in tags[1:]]
        forged = (tags[0] + sum(diff[i] * (target[i] - queries[0][i])
                                for i in range(7))) % p
        response = request({"op": "claim", "tag": forged})
        if "flag" not in response:
            raise ValueError("claim failed: " + str(response))
        return response["flag"]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("host", nargs="?", default="127.0.0.1")
    ap.add_argument("port", nargs="?", type=int, default=31337)
    args = ap.parse_args()
    print("[+] flag =", attack(args.host, args.port))

if __name__ == "__main__":
    main()

```

<a id="challenge-23"></a>

### rand\_music0



给了一对已知明文/密文，`known.txt ^ known.enc` 直接得到 keystream，但只覆盖文件前 2048 字节（明文 185133 字节，占 1\.1%），剩下的必须靠算法本身推。



算法按 32 字节一帧。每帧先由 LCG 连续产生 8 个 32 位大端字，拼成 32 字节后再按 `PERM` 做帧内置换：



$s \leftarrow (A\,s + C) \bmod M$



```Python
PERM = [23, 18, 30, 31, 5, 24, 10, 12, 20, 11, 9, 26, 6, 22, 3, 13,
        28, 14, 1, 8, 29, 25, 27, 19, 15, 7, 21, 2, 0, 16, 17, 4]

for _ in range(8):
    s = (A * s + C) % M
    frame += s.to_bytes(4, "big")
out += bytes(frame[PERM[i]] for i in range(32))
```



所以要先反置换，才能得到**连续的** LCG 输出：



```Python
orig = bytearray(32)
for i in range(32):
    orig[PERM[i]] = frame[i]
```



2048 字节 = 64 帧 × 8 字 = 512 个连续输出。不反置换直接按 4 字节切，差分毫无规律，后面一步会全错。



拿到观测值后，`M`、`A`、`C` 全未知，但 LCG 的差分有线性结构。令 $d_i = s_{i+1} - s_i$，则



$d_{i+1} \equiv A\,d_i \pmod M$



于是 $d_{i+1}d_{i-1} \equiv A^2 d_{i-1}d_i \equiv d_i^2 \pmod M$，即



$M \mid d_{i+1}d_{i-1} - d_i^2$



对多个 $i$ 取最大公约数，倍数因子被消掉，剩下 `M`：



```Python
d = [words[i + 1] - words[i] for i in range(len(words) - 1)]
M = 0
for i in range(1, len(d) - 1):
    M = gcd(M, d[i + 1] * d[i - 1] - d[i] * d[i])

A = d[1] * pow(d[0], -1, M) % M
C = (words[1] - A * words[0]) % M
```



这一步有个必须做的自校验：gcd 有可能取到 `M` 的倍数，此时 `A`、`C` 仍满足前两个同余式，但往后推会偏。用全部 512 个字验一遍：



```Python
s = words[0]
for w in words[1:]:
    s = (A * s + C) % M
    assert s == w
```



恢复出 `M = 1908698417`、`A = 1024398755`、`C = 782190347` 后，从最后一个观测字往下续推，边推边按帧拼回去即可。注意这里恢复的是**某一步的状态**，不是 `seed`，也不需要 `seed`。



#### exp



```Python
import re
from math import gcd

FRAME_BYTES, FRAME_WORDS = 32, 8
PERM = [23, 18, 30, 31, 5, 24, 10, 12, 20, 11, 9, 26, 6, 22, 3, 13,
        28, 14, 1, 8, 29, 25, 27, 19, 15, 7, 21, 2, 0, 16, 17, 4]


def xor(a, b):
    return bytes(x ^ y for x, y in zip(a, b))


def observe_words(pt, ct):
    ks, words = xor(pt, ct), []
    for f in range(len(ks) // FRAME_BYTES):
        frame = ks[f * FRAME_BYTES:(f + 1) * FRAME_BYTES]
        orig = bytearray(FRAME_BYTES)
        for i in range(FRAME_BYTES):
            orig[PERM[i]] = frame[i]          # 反置换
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

    s = words[0]
    for w in words[1:]:                       # 自校验
        s = (A * s + C) % M
        if s != w:
            raise SystemExit("[!] M 取到倍数了")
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


known_pt = open("known.txt", "rb").read()
known_ct = open("known.enc", "rb").read()
flag_ct = open("flag.enc", "rb").read()

words = observe_words(known_pt, known_ct)
M, A, C = recover(words)
print(f"M={M} A={A} C={C}，观测到 {len(words)} 个连续输出")

pt = xor(flag_ct, rebuild(M, A, C, words, len(flag_ct)))
open("recovered.png", "wb").write(pt)
assert pt[:8] == b"\x89PNG\r\n\x1a\n"

print(re.search(rb"flag\{[^}]*\}", pt).group(0).decode())
```



跑完得到 `flag{lcg_st4t3_r3c0v3ry_b34ts_0n3_t1m3_p4d}`，`recovered.png` 与原图逐字节一致。

<a id="challenge-19"></a>

### Paper Trail

记公开维修单为 $a_i$，密钥为 $k_i$，则  $a_i=k_i+k_{i+1} (mod 257)$，下标按环长取模。

65 为奇数，对各项交替求和后中间密钥相消，结果是 $2k_0$。

```Plain Text
#!/usr/bin/env python3
import argparse
import json
from pathlib import Path

def recover(data):
    p, n = data["p"], data["n"]
    c, a = data["ciphertext"], data["receipt"]
    if p != 257 or n % 2 != 1 or len(c) != n or len(a) != n:
        raise ValueError("unexpected tape parameters")
    if any(type(x) is not int or not 0 <= x < p for x in c + a):
        raise ValueError("noncanonical field element")
    # Alternating edge sums cancel all internal keys. Odd closure leaves 2*k0.
    k0 = sum((1 if i % 2 == 0 else -1) * a[i] for i in range(n)) % p
    key = [k0 * pow(2, -1, p) % p]
    for i in range(n - 1):
        key.append((a[i] - key[-1]) % p)
    if (key[-1] + key[0]) % p != a[-1]:
        raise ValueError("receipt does not close")
    message = [(x - k) % p for x, k in zip(c, key)]
    length = data["length"]
    if type(length) is not int or not 0 < length <= n:
        raise ValueError("invalid length")
    if any(x > 255 for x in message):
        raise ValueError("decoded field elements are not bytes")
    return bytes(message[:length])

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data", nargs="?", type=Path,
                    default=Path(__file__).resolve().with_name("data"))
    args = ap.parse_args()
    flag = recover(json.loads(args.data.read_text()))
    print("[+] flag =", flag.decode("ascii"))

if __name__ == "__main__":
    main()


```



<a id="week-2"></a>

## WEEK2

<a id="challenge-53"></a>

### rand\_music1



同样是一对已知明文/密文，`known.txt ^ known.enc` 得到前 2048 字节 keystream。明文 19270 字节，已知部分只占 10\.6%，剩下 89\.4% 必须靠递推推出来。



密钥流来自一个 64 位 LFSR，每步只吐一个 bit，8 步凑成一字节：



```Python
b  = state & 1                                  # 输出最低位
fb = parity(state & TAPS)                       # 抽头异或
state = (state >> 1) | (fb << 63)

byte = (byte << 1) | b                          # MSB-first 打包
```



这里有两个连带必须做对的地方。第一，递推发生在 **GF\(2\) 的 bit 级**，不是字节级，所以要先按 MSB\-first 拆开：



```Python
bits = [(b >> k) & 1 for b in ks for k in range(7, -1, -1)]
```



2048 字节得到 16384 个 bit。拿字节当 GF\(256\) 符号做分析，域就错了；拆 bit 方向反过来，同一串 bit 顺序颠倒，后面同样全错。



第二，64 位 LFSR 的每一步都是 GF\(2\) 上的线性运算，所以输出必然满足某个不超过 64 阶的线性递推：



$b_n = c_1 b_{n-1} \oplus c_2 b_{n-2} \oplus \cdots \oplus c_L b_{n-L}$



Berlekamp–Massey 求的就是最短的那个递推式，而且 $2L$ 个连续 bit 就能把它唯一确定下来。算法是增量式的：扫到第 $i$ 位时用当前递推预测，预测错了就用上一次出错时的递推去修正；当误差累积到 $2L \le i$ 时把阶数翻倍。



```Python
def bm(seq):
    C, B, L, m = [1], [1], 0, 1
    for i in range(len(seq)):
        d = seq[i]
        for j in range(1, L + 1):
            d ^= C[j] & seq[i - j]              # 预测 vs 实际
        if d == 0:
            m += 1
        else:
            T = C[:]
            if len(C) < len(B) + m:
                C += [0] * (len(B) + m - len(C))
            for j in range(len(B)):
                C[j + m] ^= B[j]                # 用旧递推修正
            if 2 * L <= i:
                L, B, m = i + 1 - L, T, 1       # 阶数翻倍
            else:
                m += 1
    return L, C[:L + 1]
```



阶数随输入长度收敛：只给 64 bit 时返回 29 阶，100 bit 时返回 49 阶，都还没收敛；到 128 bit 给出 $L=64$，再往上（512、16384 bit）稳定在 64。前两组是数据不足的过拟合，拿它预测必崩。



128 bit 起恢复出的递推恰好是抽头：



$b_n = b_{n-1} \oplus b_{n-11} \oplus b_{n-13} \oplus \cdots \oplus b_{n-63} \oplus b_{n-64}$



有了递推式，从最后 64 个已知 bit 就能往后无限推，**不需要 ****`SEED`** —— 硬去求初始状态是 $2^{64}$ 的搜索，而且完全没必要。



#### exp



```Python
def bm(seq):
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


known_pt = open("known.txt", "rb").read()
known_ct = open("known.enc", "rb").read()
flag_ct = open("flag.enc", "rb").read()

bits = to_bits(bytes(a ^ b for a, b in zip(known_pt, known_ct)))
L, C = bm(bits)
print(f"BM 阶数 L = {L}")

pred = predict(bits[:128], C, len(flag_ct) * 8)
pt = bytes(a ^ b for a, b in zip(flag_ct, to_bytes(pred, len(flag_ct))))
open("recovered.mp3", "wb").write(pt)
assert pt[:3] == b"ID3" or pt[0] == 0xFF
```



跑完 `recovered.mp3` 与原音频逐字节一致，`sha256 = 1ce4413f…3d9b8`，可直接播放。



纯 LFSR 的线性复杂度就是位宽本身，这是它不能直接当流密码用的原因 —— 真实方案必须在后面挂一个非线性滤波函数把线性结构打掉。

<a id="challenge-6"></a>

### Hidden Exponent

###### 分析

###### 第一步：求 k（离散对数）

`p = 10^9+7`，`p - 1 = 2 × 500000003`。`sqrt(p) ≈ 31623`，BSGS 空间极小；用 Pohlig–Hellman 更直接：两个小因子都是素数，`mod 2` 那一支平凡，`mod 500000003` 那一支需要一次 `sqrt(5e8) ≈ 22361` 的 BSGS。

解出 k = 1234567（出题人设定的小整数，但参赛者并不知道）。

###### 第二步：还原 r1

题目没有直接给 `r1`，只给了 `delta = (r1 - k) mod m1`。必须先拿到 `k` 才能取回：

```Plain Text
r1 = (k + delta) mod m1
```

这是本题的"钩子"：跳过 DLP 就永远凑不出 `r1`。

###### 第三步：广义 CRT

`m1 = d·a`，`m2 = d·b`，其中 `d = 1000003`，`a = 10^80+12345`，`b = 10^80+67891`（`a`、`b` 互素）。

所以 `gcd(m1, m2) = 1000003 ≠ 1` —— 直接套标准 CRT / `sympy.ntheory.modular.crt` 会失败，必须用广义（非互素）CRT：

1\.先做可行性检查：`(r2 - r1) mod d == 0`，否则无解；

2\.记 `M1 = m1/d`，`M2 = m2/d`，令 `x = r1 + m1·t`，代入得

`t ≡ ((r2 - r1)/d) · M1^{-1} (mod M2)`；

3\.`x = (r1 + m1·t) mod lcm(m1, m2)`。

模数规模：`m1, m2` 各约 286 bit，`lcm ≈ 552 bit`；而 `x = int(flag)` 只有 335 bit。因为 `x < lcm`，解在 `[0, lcm)` 内唯一，取出来后直接 `to_bytes` 就是 flag。

###### 代码

```Java
from sage.all import inverse_mod, Mod, ZZ, gcd, discrete_log

p = 1000000007
g = 5
c = 211171726
m1 = 100000300000000000000000000000000000000000000000000000000000000000000000000012345037035
m2 = 100000300000000000000000000000000000000000000000000000000000000000000000000067891203673
delta = 27705573256515921690950186937425403680629707699767411504237043669144368553912561863644
r2 = 27705573256515921690950186937425403680629707699767411504237018353433624995459708909535

k = discrete_log(Mod(c, p), Mod(g, p))
print("k =", k)

r1 = (ZZ(k) + ZZ(delta)) % ZZ(m1)

d = gcd(m1, m2)
print("gcd(m1, m2) =", d)

if (r1 - r2) % d != 0:
    raise ValueError("CRT system has no solution")

m1d = ZZ(m1) // d
m2d = ZZ(m2) // d
rhs = (ZZ(r2) - ZZ(r1)) // d

t = (rhs * inverse_mod(m1d, m2d)) % m2d

lcm = ZZ(m1) // d * ZZ(m2)
x = (ZZ(r1) + ZZ(m1) * t) % lcm

assert x % m1 == r1
assert x % m2 == r2
assert pow(g, k, p) == c

flag = int(x).to_bytes((int(x).bit_length() + 7) // 8, "big")
print("x =", x)
print("flag =", flag.decode())

```

<a id="challenge-46"></a>

### Continued Loss

a、b先各取236 / 100位奇数，再同乘一个384位奇数

```Plain Text
a = s*A,   b = s*B,   gcd(A, B) = 1
```

泄漏是开方差，留156位小数

```Plain Text
leak = f"{Decimal(a*a + 2*b).sqrt() - a:.156f}"
```

有理化一下，主项就是约分后的比例

a、b乘的是同一个s，比例把s约干净了，leak里只剩236位的B/A

二阶项b^2/\(2a^3\) \< 2^\-887，可以直接丨

截断误差5e\-157 ≈ 2^\-519，连分数要命中只要求eps \< 1/\(2A^2\) = 2^\-473，还有46位余量

leak别过float，53位尾数能把156位小数全废掉

分母上界盖住236位，取2^256是因为误差比任意两个候选分数的间距 1/\(A\*2^256\) \> 2^\-492小得多

hint是a\*b mod p，除掉AB只剩s^2

p ≡ 3 \(mod 4\)，开方有闭式，两个根里s是小的那个

```Python
from fractions import Fraction
from hashlib import sha256

from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad

leak = 
p = 
hint = 
iv = 
ct = 

B, A = Fraction(leak).limit_denominator(1 << 256).as_integer_ratio()

s = pow(hint * pow(A * B, -1, p) % p, (p + 1) // 4, p)
s = min(s, p - s)

a, b = A * s, B * s
key = sha256(f'{a}:{b}'.encode()).digest()
print(unpad(AES.new(key, AES.MODE_CBC, iv).decrypt(ct), 16).decode())
```

<a id="challenge-48"></a>

### Smooth Trap

p\-1 = S \* R，S是2乘56个8000以下素数的积（631位），R是400位素数，q是普通强素数，n = p\*q

公开n,e,c,L

```Plain Text
dr = pow(e, -1, R)          # 只对 R 求逆
Q  = e * dr - 1             # R | Q，只有 432 位
h  = 2****k + alpha * k****6    # k ∈ [7000, 9000]，alpha ∈ [3, 9]
L  = Q * h + r**2           # r 是 1023 位素数
```

泄漏的只是p\-1的R那一侧

要是拿到e\*dp \- 1，一次gcd就结束了

这里光滑部分S得自己补

位数能对上，r^2 2046位小于h 8007位，L 8438位，整除是精确的

```Plain Text
L // h == Q
L %  h == r**2        # 完全平方，根是 1023 位素数
```

h未知，枚举7×2001个\(alpha,k\)

判据用完全平方且超过2000位

h' = 2h \+ delta，delta ≈ alpha\* k^6 ≈ 2^78，Q\*delta ≈ 2^510比r^2 ≈ 2^2046小太多，余数还停在2046位，只是被平移了一个非平方量

平方判定是精确的，全表唯一，命中\(alpha, k\) =（6，8341）

补S用Pollard p\-1的形态

S的素因子幂都≤ 8000，取M = prod\_\{q\<=B\} q^floor\(log\_q B\)（B ≥ 8000）就盖住了S，再加上R \| Q

$p-1 = SR \mid MQ \;\Longrightarrow\; 2^{MQ}\equiv 1 \pmod p$

一次gcd出p

```Python
from math import gcd, isqrt
from Crypto.Util.number import long_to_bytes
def sieve(n):
    s = bytearray([1]) * (n + 1)
    s[0] = s[1] = 0
    for i in range(2, int(n ** 0.5) + 1):
        if s[i]:
            s[i * i::i] = bytearray(len(s[i * i::i]))
    return [i for i in range(n + 1) if s[i]]
n = 
e = 
c = 
L = 
for alpha in range(3, 10):
    for k in range(7000, 9001):
        h = (1 << k) + alpha * k ** 6
        u = L % h
        rt = isqrt(u)
        if rt * rt == u and u.bit_length() > 2000:
            break
    else:
        continue
    break

Q = L // h

B = 10 ** 5
a = 2
for q in sieve(B):
    nq = 1
    while q ** (nq + 1) <= B:
        nq += 1
    a = pow(a, q ** nq, n)
a = pow(a, Q, n)

p = gcd(a - 1, n)
q = n // p
print(long_to_bytes(pow(c, pow(e, -1, (p - 1) * (q - 1)), n)).decode())

```

<a id="challenge-55"></a>

### Echo

构造 E=GF\(2^48\)，把整数的二进制位作为多项式系数还原 a、b。a 是乘法生成元，b=a^s。

乘法群阶为：

2^48\-1 = 3^2 \* 5 \* 7 \* 13 \* 17 \* 97 \* 241 \* 257 \* 673

阶非常光滑，使用 `discrete_log(b, a, ord=2**48-1, operation='*')` 可以恢复唯一的 s∈\[0,2^48\-2\]

将 s 编码成 6 字节大端整数。每个列表单独计算：

SHAKE256\(b'SYC\-SAGE\-V2\|' \+ label\.encode\(\) \+ b'\|' \+ s\.to\_bytes\(6,'big'\)\)

提取 4×列表长度字节；每 4 字节按大端转整数并模 65537。对公开系数逐项减去掩码并模 65537。校准标签为 `cal-0`、`cal-1`、`cal-2`，密文标签为 `cipher`。

在 R=GF\(65537\)\[x\] 中令 H=fg，校准关系为 Y\_i=K P\_i\+O \(mod H\)。输入差分为 P\_1\-P\_0=f、P\_2\-P\_0=g \(mod H\)。因此：

D1 = Y1\-Y0 ≡ Kf \(mod fg\)

D2 = Y2\-Y0 ≡ Kg \(mod fg\)

D1 在 R 中被 f 整除，D2 被 g 整除：模 fg 的归约只会减去 fg 的倍数，不改变整除性。故：

K mod g = \(D1 / f\) mod g

K mod f = \(D2 / g\) mod f

这里是普通多项式的精确除法，不能在商环中对零因子 f、g 求逆。参考解用 `quo_rem` 检查余数为零。

令 $kf=K mod f、kg=K mod g$，则：

K = kf \+ f \* \(\(kg\-kf\) \* inverse\_mod\(f,g\) mod g\) mod H

O = Y0\-KP0 mod H

M = \(ciphertext\-O\) \* inverse\_mod\(K,H\) mod H

生成器保证 f、g 是互异首一不可约多项式，所以它们互素；K 与 H 互素，密文唯一可逆。校验三条校准关系，检查 M 的所有 96 个系数均在 0\.\.255，再取前 `length` 字节。

还可以直接使用：

K = \(D1\+D2\) \* inverse\_mod\(f\+g,H\) mod H

因为 f\+g 模 f 等于 g、模 g 等于 f，且 gcd\(f,g\)=1，所以 f\+g 与 H 互素。也可由 uf\+vg=1 得到 K=uD1\+vD2 mod H。

```Python
#!/usr/bin/env sage
import hashlib
import json
import sys
from sage.all import GF, PolynomialRing, discrete_log

d = json.load(open(sys.argv[1] if len(sys.argv)>1 else 'data_v2.json'))
p = d['p']; width=d['width']
B = PolynomialRing(GF(2), 't')
E = GF(2**d['extension_degree'], 'z', modulus=B(d['extension_modulus']))
def decode(n):
    return E(B([(int(n) >> i) & 1 for i in range(d['extension_degree'])]))
a = decode(d['generator'])
b = decode(d['challenge'])
order = 2**d['extension_degree']-1
assert a.multiplicative_order() == order
s = int(discrete_log(b, a, ord=order, operation='*'))
assert a**s == b
print('[+] discrete logarithm recovered')

def uncover(vals, label):
    seed=s.to_bytes(6, 'big')
    buf=hashlib.shake_256(b'SYC-SAGE-V2|' + label.encode() + b'|' + seed).digest(4*len(vals))
    return [(int(v) - int.from_bytes(buf[4*i:4*i+4], 'big')%p)%p for i,v in enumerate(vals)]

R=PolynomialRing(GF(p), 'x')
f=R(d['f']); g=R(d['g']); H=f*g
P=[R(v) for v in d['calibration_inputs']]
C=[R(uncover(v,'cal-%d'%i)) for i,v in enumerate(d['calibration_outputs_masked'])]
# These divisions are exact over R after using the canonical degree-<width reps.
qg, rf = (C[1]-C[0]).quo_rem(f)
qf, rg = (C[2]-C[0]).quo_rem(g)
assert rf == 0 and rg == 0
K_mod_g = qg % g
K_mod_f = qf % f
# CRT in polynomial rings, explicit construction, avoids library-version quirks.
K = (K_mod_f + f * (((K_mod_g-K_mod_f)*f.inverse_mod(g)) % g)) % H
# Independent shortcut: f+g is a unit modulo f*g (also in characteristic 2).
K_combined = ((C[1]+C[2]-2*C[0]) * (f+g).inverse_mod(H)) % H
assert K == K_combined
O = (C[0]-K*P[0]) % H
assert all((K*v+O)%H == w for v,w in zip(P,C))
assert K.gcd(H) == 1
ct = R(uncover(d['ciphertext_masked'],'cipher'))
M = ((ct-O)*K.inverse_mod(H))%H
assert all(0 <= int(M[i]) < 256 for i in range(width))
flag = bytes(int(M[i]) for i in range(d['length']))
assert flag.startswith(b'syc{') and flag.endswith(b'}')
print('[+] flag:',flag.decode())

```

<a id="week-3"></a>

## WEEK3

<a id="challenge-68"></a>

### Sparse Whisper

###### 首先分析题目

```Plain Text
b = A · s + e  (mod q)
q = 2053, n = 5, m = 9, 噪声非零位置数 = 2
```

`s` 稠密（模 `q` 随机），`e` 只有 2 个位置是 `1..39` 的小正整数，其余 8 个位置严格为 0。

拿到 `s` 后派生 AES 密钥：

```Plain Text
KDF: 每个 s_i 取 (s_i mod 256) 转 1 字节，按顺序拼接
     末尾追加固定盐 b"::lwe-aes-week3::"
     sha256 结果的前 16 字节 = AES-128 密钥
密文: AES-CBC, iv 与 ct 均给出（PKCS#7 填充）
```

数据（`Sparse Whisper.py` 注释区 / `w3a_lwe_aes_data.py`）：

```Python
q  = 2053; n = 5; m = 9
A = [[1234, 254, 1175, 1061, 782], [1643, 1087, 684, 1015, 1696], [1801, 1602, 281, 597, 916],
     [810, 791, 882, 284, 1594], [1096, 729, 1264, 61, 4], [1060, 1345, 608, 5, 693],
     [1055, 1350, 730, 639, 391], [140, 79, 1053, 921, 1477], [560, 1997, 311, 1127, 940]]
b  = [141, 742, 214, 2041, 376, 612, 893, 1730, 483]
iv = 02056c394a20a557c87b2b506a4db760
ct = b4cc7dac2c563aa7ff8001bf2958473e00ebcf2cb190378a9c145e42fe252c774b36539ca64beceed0a0077c9b446c59d06c6b8382385af5eb4153a4c9d04200
```

LWE 的难点在于噪声未知，但这题噪声是"稀疏"的：9 条方程里最多 2 条是脏的，至少 7 条是干净的。

于是有确定性的枚举攻击：

1\.从 9 条方程里任取 5 条，组成 5×5 的模 `q` 线性方程组。`q = 2053` 是素数，任意非奇异子矩阵都能用高斯消元 \+ 模逆解出唯一的 `s'`；

2\.把 `s'` 代回全部 9 条方程，数一数有几条满足 `A_i·s' ≡ b_i (mod q)`；

3\.干净方程数 ≥ 7 的那个候选就是真 `s`。

组合数只有 `C(9,5) = 126`，其中"5 条全是干净方程"的组合有 `C(7,5) = 21` 个（占 1/6），所以随手枚举就能命中，复杂度可以忽略。

不能直接解是因为 9 条方程彼此矛盾即脏方程带噪声，随便挑 5 条解出的 `s'` 一定让另外 2 条脏方程对不上，只有挑中"全干净"的 5 条才能让 7 条全部吻合。这个残差检验就是判别器。

###### 题目说明

q 必须取素数：否则模逆可能不存在，枚举里会出现大量奇异矩阵。题目注释里明确点了这一点（"q 是素数，保证模逆存在"）。

• TE = 2 是精心选的（MM = 9, N = 5）：

◦ TE = 1 → 干净 8 条，冗余 3，判别几乎是送的；

◦ TE = 2 → 干净 7 条，C\(7,5\) = 21 个可用组合，冗余 2，容错刚好够；

◦ TE = 4 → 干净 5 条，C\(5,5\) = 1，唯一组合、零冗余，一次算术失误就无解；

◦ TE ≥ 5 → 干净方程数 4 \< n = 5，方程组欠定，枚举法直接失效。

• KDF 用 s\_i mod 256：q = 2053 远大于 256，所以 s\_i 与 s\_i \+ 256、s\_i \+ 512 会派生出相同字节 —— 但这无伤大雅，因为本题不需要密钥唯一性；如果换一个更严格的场景，应该对整个 s 做序列化。

###### 代码

```Python

import itertools
import hashlib

from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad

from w3a_lwe_aes_data import Q, N, MM, TE, A, b, iv, ct

SALT = b"::lwe-aes-week3::"

def solve_linear_mod(Mx, y, mod):
    n = len(y)
    aug = [list(Mx[i]) + [y[i] % mod] for i in range(n)]
    for col in range(n):
        piv = None
        for r in range(col, n):
            if aug[r][col] % mod:
                piv = r
                break
        if piv is None:
            return None
        aug[col], aug[piv] = aug[piv], aug[col]
        inv = pow(aug[col][col], -1, mod)
        aug[col] = [v * inv % mod for v in aug[col]]
        for r in range(n):
            if r != col and aug[r][col] % mod:
                f = aug[r][col]
                aug[r] = [(aug[r][c] - f * aug[col][c]) % mod
                          for c in range(n + 1)]
    return [aug[i][n] % mod for i in range(n)]

def residual_good(s):
    good = 0
    for i in range(MM):
        val = sum(A[i][j] * s[j] for j in range(N)) % Q
        if val == b[i] % Q:
            good += 1
    return good

def main():
    found = None
    for comb in itertools.combinations(range(MM), N):
        sub = [A[i] for i in comb]
        yy = [b[i] for i in comb]
        s = solve_linear_mod(sub, yy, Q)
        if s is None:
            continue
        good = residual_good(s)
        if good >= MM - TE:
            found = s
            break

    if found is None:
        print(" no sparse solution found")
        return

    s = found
    print("recovered s =", s)

    raw = b"".join((int(x) % 256).to_bytes(1, "big") for x in s)
    key = hashlib.sha256(raw + SALT).digest()[:16]

    pt = AES.new(key, AES.MODE_CBC, iv).decrypt(ct)
    pt = unpad(pt, 16)
    print("FLAG =", pt.decode())

if __name__ == "__main__":
    main()

```

<a id="challenge-69"></a>

### Prime in the Noise

看到题目有如下

```Plain Text
b = A · s + e  (mod q)
n = 16, sparse = 4, m = 7, 噪声非零位置数 = 2
q = 4294967311 = 2^32 + 15 （素数，刚好大于 2^32）
```

- `s` 有 16 个分量，只有 4 个非零，其余 12 个恒为 0；

- 这 4 个非零值，按下标升序排列，正好是 RSA 素数 `p` 的 4 个 32 bit 分片（高位 → 低位）；

- 公开 `N`（256 bit）、`e = 65537`、`c`，以及 LWE 样本 `(A, b, q)`。

即：不还原稀疏 LWE 就拿不到 `p`，拿不到 `p` 就分解不了 `N`。

###### 分析

###### 双重枚举

1\.支撑枚举（哪些位置非零）：`C(16,4) = 1820`；

2\.方程枚举（用哪 4 条干净方程解 4 元方程组）：`C(7,4) = 35`。

总共 `1820 × 35 = 63700` 次 4×4 模线性方程组求解，每次再花 `O(m·n)` 做残差检验 —— 纯 Python 一秒级，完全可接受。

判据：解出的 4 个值代回全部 7 条方程，恰好有 ≥ 5 条吻合（`m - TE = 7 - 2 = 5`）。吻合就说明支撑选对了、方程也挑中了干净的那些。

###### 枚举支撑是可行的

因为 `s` 本身稀疏（`2^16` 个位置组合 → 只需 `C(16,4)`），这比"枚举 `s` 的取值"（`q^4 ≈ 2^128`）小得多。这是稀疏秘密的经典攻击面。

###### 重组与验证

拿到 4 个分片后按支撑升序拼接：

```Plain Text
p = shard[0] << 96 | shard[1] << 64 | shard[2] << 32 | shard[3]
```

题目已经用 `all(v != 0 for v in parts)` 保证 4 个分片都非零，所以不会出现"分片为 0 导致支撑退化"的情况。

最后用 `N % p == 0` 一票验证 —— 这一条比任何残差检验都硬，它就是本题的 ground truth。拼对了，RSA 立刻崩。

###### 关于"能不能硬分解 N"

`N` 只有 256 bit，其中一个因子是 128 bit。理论上用 ECM 硬撬 128 bit 因子是可能的（38–39 位十进制），代价是单机几十分钟到几小时，且成功率不确定；直接 GNFS 反而更慢。所以预期解只有一条：从 LWE 泄漏里还原 `p`。题目提示里也写明了这一点。

###### 代码

```Python
import itertools

from w3b_lwe_rsa_data import (N_DIM, SPARSE, M_ROWS, TE,
                              Q, A, b, N, E, C)

def solve_linear_mod(Mx, y, mod):
    n = len(y)
    aug = [list(Mx[i]) + [y[i] % mod] for i in range(n)]
    for col in range(n):
        piv = None
        for r in range(col, n):
            if aug[r][col] % mod:
                piv = r
                break
        if piv is None:
            return None
        aug[col], aug[piv] = aug[piv], aug[col]
        inv = pow(aug[col][col], -1, mod)
        aug[col] = [v * inv % mod for v in aug[col]]
        for r in range(n):
            if r != col and aug[r][col] % mod:
                f = aug[r][col]
                aug[r] = [(aug[r][c] - f * aug[col][c]) % mod
                          for c in range(n + 1)]
    return [aug[i][n] % mod for i in range(n)]

def residual_count(vals, support):
    good = 0
    for i in range(M_ROWS):
        acc = 0
        for k, j in enumerate(support):
            acc += A[i][j] * vals[k]
        if acc % Q == b[i] % Q:
            good += 1
    return good

def try_p(p):
    if p <= 1 or p >= N:
        return None
    if N % p == 0:
        return p
    return None

def main():
    found_p = None

    for support in itertools.combinations(range(N_DIM), SPARSE):
        sol = None
        for rows in itertools.combinations(range(M_ROWS), SPARSE):
            Mm = [[A[r][j] for j in support] for r in rows]
            yy = [b[r] for r in rows]
            vals = solve_linear_mod(Mm, yy, Q)
            if vals is None:
                continue
            if residual_count(vals, support) >= M_ROWS - TE:
                raw = b"".join(int(v % (2 ** 32)).to_bytes(4, "big")
                               for v in vals)
                cand = int.from_bytes(raw, "big")
                if try_p(cand):
                    sol = (support, vals, cand)
                    break
        if sol:
            found_p = sol
            break

    if not found_p:
        print(" failed to recover p")
        return

    support, vals, p = found_p
    print("support =", support, " vals =", vals)
    print(" p =", p)

    q0 = N // p
    phi = (p - 1) * (q0 - 1)
    d = pow(E, -1, phi)
    m = pow(C, d, N)
    flag = m.to_bytes((m.bit_length() + 7) // 8, "big")
    print("FLAG =", flag.decode(errors="replace"))

if __name__ == "__main__":
    main()

```

<a id="challenge-74"></a>

### Take Your Random

m160位，只留高32位，再叠±1024的噪声，低72位又给了low，中间剩56位不确定

代数上写成一个未知量

$ x_0 = \text{low} + 2^{72}u,\qquad u < 2^{88} $

递推展开

$A_i = a^i,\qquad C_i = \frac{b\,(a^i-1)}{a-1},\qquad s_i \equiv A_i x_0 + C_i \pmod m 
$

代码里从A=1, C=0起，每步A \<\- a\* A、C \<\- a\* C \+ b真实状态写成

$ s_i = y_i\,2^{128} + r_i,\qquad 0 \le r_i < 2^{128} $

y\_i带±1024噪声，相当于s\_i和y\_i\* 2^128差e\_i\*2^128，\|e\_i\| \<= 1024代进去

$ A_i\,2^{72}u + (C_i + A_i\,\text{low} - y_i\,2^{128}) \equiv r_i - e_i\,2^{128} \pmod m $

右边每维都在2^128 \+ 1024\*2^128 \< 2^138以内，这就是要挖的短向量u只有88位，直接进格会被忽略，用K = 2^50抬到同一量级

最后一维乘CC = 2^138，只用来筛行

$ D_i = (C_i + A_i\,\text{low} - y_i\,2^{128}) \bmod m,\qquad K = 2^{50},\quad CC = 2^{138} $

16维（14 个状态加2个附加坐标），第一段m\*I管模约化

$M=\begin{pmatrix}
m I_{14} & 0 & 0\\
A_0 2^{72}\ \cdots\ A_{13}2^{72} & K & 0\\
D_0\ \cdots\ D_{13} & 0 & CC
\end{pmatrix}$

LLL后最后一维是±CC的那行就是解，u = \|v\[14\]\| // K回代得x0，重跑 14步拿末状态，key = sha256\(long\_to\_bytes\(s\_13\)\)

```Python
from hashlib import sha256

from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad
from Crypto.Util.number import long_to_bytes
from sage.all import Matrix, ZZ

m = 
a = 
b = 
shift, noise, low_bits =
low = 
ys = 
iv = 
ct =
n = len(ys)
A, C = [1], [0]
for _ in range(n - 1):
    A.append(A[-1] * a % m)
    C.append((C[-1] * a + b) % m)

K = 1 << (shift + 10 + low_bits - m.bit_length())      # 2^50
CC = 1 << (shift + 10)                                 # 2^138
D = [((y << shift) - A[i] * low - C[i]) % m for i, y in enumerate(ys)]

B = [[m if i == j else 0 for j in range(n + 2)] for i in range(n)]
B.append([A[i] * (1 << low_bits) % m for i in range(n)] + [K, 0])
B.append(D + [0, CC])

for row in Matrix(ZZ, B).LLL():
    if abs(row[-1]) == CC and row[n] % K == 0:
        s0 = low + (1 << low_bits) * (abs(int(row[n])) // K)
        break

st = [s0]
for _ in range(n - 1):
    st.append((a * st[-1] + b) % m)
print(unpad(AES.new(sha256(long_to_bytes(st[-1])).digest(), AES.MODE_CBC, iv=iv).decrypt(ct), 16).decode())
```

<a id="challenge-76"></a>

### Learning with big erro\.\.\.



标准 LWE 是



$b = A s + e \pmod q,\qquad q = 2^{31}-1,\ n = 22,\ m = 58,\ |e_i| \le E = 2^{21}$



一般情形下 $s$ 均匀随机，$e$ 也看不出来，实例是硬的。但这里的 $s$ 不是随机的：它是 flag 的字节序列，每个分量都是可打印 ASCII，不超过 $0x7e$。也就是说



$\|s\| \approx 454,\qquad q \approx 2\times 10^9$



**两个未知量在 **$\mathbb{Z}_q$** 里都是矮子**，这就是全部突破口。



用 Gaussian heuristic 先判断这个实例到底可不可解。构造 Kannan 嵌入，维度 $d = n + m + 1 = 81$，行列式 $\det = q^m = q^{58}$：



$\mathrm{GH} = \sqrt{\frac{d}{2\pi e}}\cdot \det^{1/d} = \sqrt{\frac{81}{17.079}}\cdot q^{58/81} \approx 1.047\times 10^7$



而目标短向量 $(s, -e, -1)$ 的范数是



$\|(s,e)\| = \sqrt{454^2 + (8.83\times10^6)^2} \approx 8.83\times 10^6$



比值 $0.84 < 1$，说明目标向量比格的典型最短向量还短，可以被归约算法挖出来。注意这里的范数主要来自噪声（$\|e\|\approx 8.8\times10^6$，$\|s\|$ 只占平方和的 $0.000000\%$），所以决定性因素是噪声率 $\alpha = E/q = 2^{-10}$ 足够小，ASCII 约束只保证了 $s$ 不会把范数顶上去。



格的构造用 q\-ary 格加一维嵌入标记：



$B=\begin{pmatrix} I_n & A^T & 0\\ 0 & qI_m & 0\\ 0 & b & 1\end{pmatrix}$



验证 $(s,-e,-1)$ 确实在格中：取 $x = s$，$z = -k$，$t = -1$，其中 $b = As + e - qk$，则



$x(I \mid A^T \mid 0) + z(0 \mid qI \mid 0) + t(0 \mid b \mid 1) = (s,\ As + qz + tb,\ t) = (s,\ -e,\ -1)$



比值 0\.84 已经贴着临界，所以纯 LLL 压不下来，必须上 BKZ 并逐级加大 block size：LLL 跑 0\.26 s 失败，BKZ\-20 跑 0\.68 s 仍然失败，BKZ\-30 跑到 16\.35 s 才把目标向量挖出来。



归约完成后扫最后一维为 $\pm 1$ 的行，把前 $n$ 个分量模 $q$ 转成字符，全是可打印 ASCII 的那行就是 $s$。注意 LLL/BKZ 输出的基符号是任意的，两个符号都要试。



#### exp



```Python
import json
import math
import time

from fpylll import BKZ, IntegerMatrix, LLL

d = json.load(open("chall/data.json"))
q, n, m, A, b = d["q"], d["n"], d["m"], d["A"], d["b"]

dim = n + m + 1
gh = math.sqrt(dim / (2 * math.pi * math.e)) * q ** (m / dim)
print(f"维度 {dim}, GH ≈ {gh:.3e}")


def try_block(block):
    B = IntegerMatrix(dim, dim)
    for i in range(n):                       # [ I_n | A^T | 0 ]
        B[i, i] = 1
        for r in range(m):
            B[i, n + r] = A[r][i]
    for r in range(m):                       # [ 0 | qI_m | 0 ]
        B[n + r, n + r] = q
    for r in range(m):                       # [ 0 | b | 1 ]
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
        for sign in (1, -1):                 # 归约结果可能是 -v
            cand = [(sign * B[row, i]) % q for i in range(n)]
            if all(32 <= c < 127 for c in cand):
                return "".join(map(chr, cand)), dt
    return None, dt


for block in (0, 20, 30, 40):
    label = "LLL" if block == 0 else f"BKZ-{block}"
    got, dt = try_block(block)
    if got:
        print(f"{label} 成功（{dt:.2f}s）")
        print(got)
        break
    print(f"{label} 失败（{dt:.2f}s）")
```



跑完得到 `flag{0v3r_th3_r41nb0w}`。



顺带一提，把噪声调大到 $E \ge q/2^{27}$ 之后 $m$ 个样本凑不够 flag 的熵（$22\log_2 95 \approx 144.5$ bit），实例会从「难」直接变成「多解」；调到 $E \sim q/2$ 就更彻底，$e \bmod q$ 成了均匀分布，$b$ 与 $s$ 统计独立，什么算法都没用。

<a id="challenge-79"></a>

### Masked Kernel 

公开参数：

$P=31,\ N=256,\ m=64,\ c=4,\ Q=28,\ \sigma=\frac{1}{4}$

每轮查询返回：

$b=As+Gy+e\pmod{31}$

其中：

- $s_j\in{-2,-1,0,1,2}$，共 $N=256$ 维；

- $A$ 极稀疏，每行 3 个非零项；

- $y$ 每轮私有刷新；

- $e$ 为离散高斯噪声。

flag 加密：

$key=SHA256(ser_secret(s))$

$flag=ciphertext\oplus SHAKE256(key\parallel nonce)$

因此恢复完整 $s$ 即可解密 flag。

核心观察

把前 $K$ 轮查询直接堆叠，并把每轮 $y_q$ 也当作未知量：

![image\.png](assets/image%203.png)

$未知数：$

N\+Kc=256\+4K

$方程数：$

Km=64K

$当$

![image\.png](assets/image%2010.png)

同时 σ=1/4，噪声几乎为零：

Pr⁡\[e=0\]≈0\.99933

$全部 1792 条观测中非零噪声期望仅约 1.2 条。绝大多数行是精确方程，冗余行可用于一致性筛选。$

读取 `data.json`。对每条记录，用公开展开规则重建 $A_q,G_q$。取前 $K=10$ 组，拼成增广矩阵：

$640\times296$，在 $\mathbb{F}_{31}$ 上做高斯消元，求逆用：

$x^{-1}=x^{29}\mod31$检查一致性并解出 $s$。验证 $s$ 的每个分量落在 $[-2,2]$，即取值为：

$0,1,2,29,30$，用解出的 $s$ 计算 key 并解密 flag。

固定实例结果：

矩阵 $640\times296$，秩为 296；

无不一致行；

解唯一；

用全部 28 组复核，仅 query 13、row 48 一条观测带噪声 $+1$。

```Python
import argparse
import hashlib
import json
import os
import socket
import sys

if __file__:
    _THIS_DIR = os.path.dirname(os.path.abspath(__file__))
    if os.path.basename(_THIS_DIR) == "solver":
        _PROJECT_ROOT = os.path.dirname(_THIS_DIR)
        # masked_kernel/ has lived both at the project root and under chall/;
        # accept either layout so the solver keeps working after repackaging.
        for _candidate in (_PROJECT_ROOT, os.path.join(_PROJECT_ROOT, "chall")):
            if os.path.isdir(os.path.join(_candidate, "masked_kernel")) and _candidate not in sys.path:
                sys.path.insert(0, _candidate)

from sage.all import Matrix, ZZ

import numpy as np

from masked_kernel.algebra import expand_A, expand_G
from masked_kernel.oracle import ser_secret, shake_stream, xor_bytes
from masked_kernel.params import ChallengeParams
from masked_kernel.probability import (
    base_noise_pmf,
    kernel_noise_pmf,
    likelihood_table,
    pmf_entropy,
)

VALUES = [-2, -1, 0, 1, 2]
VALUES_ARRAY = np.array(VALUES, dtype=np.int64)

def short_integer_kernel(G, max_vectors=16):
    if max_vectors <= 0:
        return []

    mat = Matrix(ZZ, G).transpose()
    kernel = mat.right_kernel().basis_matrix()
    if kernel.nrows() == 0:
        return []

    reduced = kernel.LLL()
    out = []
    for row in reduced.rows():
        vec = [int(x) for x in row]
        if any(vec):
            out.append(vec)
        if len(out) >= max_vectors:
            break
    return out

def short_mod_kernel(G, mod, max_vectors=16):
    if max_vectors <= 0:
        return []

    row_count = len(G)
    col_count = len(G[0]) if G else 0
    rows = []
    for col in range(col_count):
        row = [int(G[row_idx][col]) for row_idx in range(row_count)]
        row.extend(-int(mod) if z_col == col else 0 for z_col in range(col_count))
        rows.append(row)

    mat = Matrix(ZZ, rows)
    kernel = mat.right_kernel().basis_matrix()
    if kernel.nrows() == 0:
        return []

    reduced = kernel.LLL()
    projected = []
    for row in reduced.rows():
        vec = [int(x) for x in row[:row_count]]
        if not any(vec):
            continue
        projected.append(vec)

    if not projected:
        return []

    reduced_projected = Matrix(ZZ, projected).LLL()
    out = []
    seen = set()
    for row in reduced_projected.rows():
        vec = [int(x) for x in row]
        if not any(vec):
            continue
        key = tuple(vec)
        if key in seen:
            continue
        if all(
            sum(vec[row_idx] * int(G[row_idx][col]) for row_idx in range(row_count))
            % int(mod)
            == 0
            for col in range(col_count)
        ):
            seen.add(key)
            out.append(vec)
        if len(out) >= max_vectors:
            break
    return out

def make_factor(h, A, b, params):
    if len(h) != len(A) or len(h) != len(b):
        raise ValueError("h, A, and b must have matching row counts")

    coeffs = {}
    for row_idx, h_coeff in enumerate(h):
        h_coeff = int(h_coeff)
        if h_coeff == 0:
            continue
        for col, a_coeff in A[row_idx]:
            col = int(col)
            coeffs[col] = (coeffs.get(col, 0) + h_coeff * int(a_coeff)) % params.P

    row = sorted((idx, coeff % params.P) for idx, coeff in coeffs.items() if coeff % params.P)
    obs = sum(int(h_i) * int(b_i) for h_i, b_i in zip(h, b)) % params.P
    base = base_noise_pmf(params.P, params.noise_sigma_num, params.noise_sigma_den)
    pmf = kernel_noise_pmf(h, params.P, base)
    return {
        "row": row,
        "obs": int(obs),
        "ll": likelihood_table(obs, pmf, params.P),
        "entropy": pmf_entropy(pmf),
        "h_l1": sum(abs(int(x)) for x in h),
    }

def collect_local_factors(
    oracle,
    params,
    max_vectors_per_query=12,
    entropy_cutoff=4.90,
    max_factors=4096,
):
    candidates = []
    entropy_values = []
    h_l1_values = []
    row_rejected = 0
    entropy_rejected = 0
    for idx in range(params.max_queries):
        rec = oracle.query("local-%04d" % idx)
        seed = bytes.fromhex(rec["seed"])
        A = expand_A(seed, params)
        G = expand_G(seed, params)
        for h in short_mod_kernel(G, params.P, max_vectors=max_vectors_per_query):
            factor = make_factor(h, A, rec["b"], params)
            entropy_values.append(float(factor["entropy"]))
            h_l1_values.append(int(factor["h_l1"]))
            if not 1 <= len(factor["row"]) <= 96:
                row_rejected += 1
            elif factor["entropy"] < entropy_cutoff:
                candidates.append(factor)
            else:
                entropy_rejected += 1

    factors = sorted(candidates, key=lambda factor: (factor["entropy"], factor["h_l1"]))
    if max_factors is not None:
        factors = factors[: int(max_factors)]
    if not factors:
        entropy_range = (
            (min(entropy_values), max(entropy_values)) if entropy_values else (None, None)
        )
        h_l1_range = (min(h_l1_values), max(h_l1_values)) if h_l1_values else (None, None)
        raise RuntimeError(
            "no local factors collected: "
            "queries=%d max_vectors_per_query=%d entropy_cutoff=%.3f "
            "generated=%d row_rejected=%d entropy_rejected=%d "
            "entropy_range=%s h_l1_range=%s"
            % (
                params.max_queries,
                max_vectors_per_query,
                entropy_cutoff,
                len(entropy_values),
                row_rejected,
                entropy_rejected,
                entropy_range,
                h_l1_range,
            )
        )
    return factors

class StaticOracle:
    """Replays a captured transcript so the local collector can be reused."""

    def __init__(self, path):
        with open(path) as f:
            data = json.load(f)
        self.info = data["info"]
        self.params = params_from_hello(self.info)
        self.records = list(data["queries"])
        self.index = 0

    def query(self, msg):
        if self.index >= len(self.records):
            raise RuntimeError("static transcript exhausted after %d queries" % self.index)
        record = self.records[self.index]
        self.index += 1
        return record

def recv_json(f):
    line = f.readline()
    if not line:
        raise EOFError("connection closed")
    return json.loads(line.decode())

def send_json(f, obj):
    f.write((json.dumps(obj, separators=(",", ":")) + "\n").encode())
    f.flush()
    return recv_json(f)

def decrypt_flag(info, secret):
    key = hashlib.sha256(ser_secret(secret)).digest()
    nonce = bytes.fromhex(info["nonce"])
    ciphertext = bytes.fromhex(info["ciphertext"])
    return xor_bytes(ciphertext, shake_stream(key, nonce, len(ciphertext)))

def params_from_hello(info):
    params = ChallengeParams(
        P=int(info["P"]),
        n=int(info["n"]),
        l=int(info["l"]),
        eta=int(info["eta"]),
        mask_rows=int(info["mask_rows"]),
        mask_cols=int(info["mask_cols"]),
        a_row_weight=int(info["a_row_weight"]),
        noise_sigma_num=int(info["noise_sigma_num"]),
        noise_sigma_den=int(info["noise_sigma_den"]),
        max_queries=int(info["max_queries"]),
        seed_bytes=int(info["seed_bytes"]),
    )
    params.validate()
    return params

def collect_remote_factors(host, port, max_vectors_per_query):
    entropy_cutoff = 4.90
    max_factors = 4096
    candidates = []
    entropy_values = []
    h_l1_values = []
    row_rejected = 0
    entropy_rejected = 0

    with socket.create_connection((host, int(port)), timeout=10) as sock:
        with sock.makefile("rwb", buffering=0) as f:
            recv_json(f)
            info = send_json(f, {"cmd": "hello"})
            if "error" in info:
                raise RuntimeError("remote hello failed: %s" % info["error"])
            params = params_from_hello(info)

            for idx in range(params.max_queries):
                rec = send_json(f, {"cmd": "query", "msg": "solve-%04d" % idx})
                if "error" in rec:
                    raise RuntimeError("remote query %d failed: %s" % (idx, rec["error"]))
                seed = bytes.fromhex(rec["seed"])
                A = expand_A(seed, params)
                G = expand_G(seed, params)
                for h in short_mod_kernel(G, params.P, max_vectors=max_vectors_per_query):
                    factor = make_factor(h, A, rec["b"], params)
                    entropy_values.append(float(factor["entropy"]))
                    h_l1_values.append(int(factor["h_l1"]))
                    if not 1 <= len(factor["row"]) <= 96:
                        row_rejected += 1
                    elif factor["entropy"] < entropy_cutoff:
                        candidates.append(factor)
                    else:
                        entropy_rejected += 1

    factors = sorted(candidates, key=lambda factor: (factor["entropy"], factor["h_l1"]))
    factors = factors[:max_factors]
    if not factors:
        entropy_range = (
            (min(entropy_values), max(entropy_values)) if entropy_values else (None, None)
        )
        h_l1_range = (min(h_l1_values), max(h_l1_values)) if h_l1_values else (None, None)
        raise RuntimeError(
            "no remote factors collected: "
            "queries=%d max_vectors_per_query=%d entropy_cutoff=%.3f "
            "generated=%d row_rejected=%d entropy_rejected=%d "
            "entropy_range=%s h_l1_range=%s"
            % (
                params.max_queries,
                max_vectors_per_query,
                entropy_cutoff,
                len(entropy_values),
                row_rejected,
                entropy_rejected,
                entropy_range,
                h_l1_range,
            )
        )
    return info, params, factors

def score_secret(factors, secret, P):
    score = 0.0
    for factor in factors:
        residue = 0
        for idx, coeff in factor["row"]:
            residue += int(coeff) * int(secret[int(idx)])
        score += float(factor["ll"][residue % P])
    return score

def mle_repair(factors, params, start, passes):
    secret = [int(x) for x in start]
    current = []
    for factor in factors:
        residue = 0
        for idx, coeff in factor["row"]:
            residue += int(coeff) * int(secret[int(idx)])
        current.append(residue % params.P)

    var_factors = [[] for _ in range(params.secret_dim)]
    for fidx, factor in enumerate(factors):
        for idx, coeff in factor["row"]:
            var_factors[int(idx)].append((fidx, int(coeff) % params.P))

    score = sum(float(factor["ll"][current[fidx]]) for fidx, factor in enumerate(factors))
    best = secret[:]
    best_score = score
    orders = (list(range(params.secret_dim)), list(reversed(range(params.secret_dim))))

    for pass_idx in range(int(passes)):
        changed = 0
        for idx in orders[pass_idx % len(orders)]:
            old = secret[idx]
            best_value = old
            best_delta = 0.0
            for value in VALUES:
                if value == old:
                    continue
                diff = int(value) - int(old)
                delta = 0.0
                for fidx, coeff in var_factors[idx]:
                    old_residue = current[fidx]
                    new_residue = (old_residue + coeff * diff) % params.P
                    delta += (
                        float(factors[fidx]["ll"][new_residue])
                        - float(factors[fidx]["ll"][old_residue])
                    )
                if delta > best_delta:
                    best_delta = delta
                    best_value = int(value)
            if best_value != old:
                diff = best_value - old
                for fidx, coeff in var_factors[idx]:
                    current[fidx] = (current[fidx] + coeff * diff) % params.P
                secret[idx] = best_value
                score += best_delta
                changed += 1
                if score > best_score:
                    best_score = score
                    best = secret[:]
        if changed == 0:
            break
    return best

class BPDecoder:
    def __init__(self, factors, params):
        self.factors = list(factors)
        self.params = params
        self.P = int(params.P)
        self.S = len(VALUES)
        self.var_edges = [[] for _ in range(params.secret_dim)]
        self.residues = []
        self.potentials = []
        self.potential_shifts = []
        for fidx, factor in enumerate(self.factors):
            residues_for_factor = []
            for local_idx, (var_idx, coeff) in enumerate(factor["row"]):
                self.var_edges[int(var_idx)].append((fidx, local_idx))
                residues_for_factor.append((int(coeff) * VALUES_ARRAY) % self.P)
            self.residues.append(residues_for_factor)

            ll = np.array(factor["ll"], dtype=np.float64)
            potential = np.exp(ll - float(np.max(ll)))
            self.potentials.append(potential)
            shifts = np.empty((self.P, self.P), dtype=np.float64)
            for residue in range(self.P):
                shifts[residue, :] = np.roll(potential, -residue)
            self.potential_shifts.append(shifts)

        self.v2f = []
        self.f2v = []
        self.beliefs = np.full((params.secret_dim, self.S), 1.0 / self.S, dtype=np.float64)

    def reset(self):
        self.v2f = []
        self.f2v = []
        for factor in self.factors:
            degree = len(factor["row"])
            self.v2f.append(np.full((degree, self.S), 1.0 / self.S, dtype=np.float64))
            self.f2v.append(np.full((degree, self.S), 1.0 / self.S, dtype=np.float64))
        self.beliefs[:, :] = 1.0 / self.S

    def factor_update(self, damping):
        damping = float(damping)
        for fidx, factor in enumerate(self.factors):
            degree = len(factor["row"])
            if degree == 0:
                continue

            dist = np.zeros((degree, self.P), dtype=np.float64)
            for local_idx in range(degree):
                np.add.at(
                    dist[local_idx],
                    self.residues[fidx][local_idx],
                    self.v2f[fidx][local_idx],
                )

            fftd = np.fft.fft(dist, axis=1)
            prefix = np.empty((degree + 1, self.P), dtype=np.complex128)
            suffix = np.empty((degree + 1, self.P), dtype=np.complex128)
            prefix[0, :] = 1.0
            suffix[degree, :] = 1.0
            for local_idx in range(degree):
                prefix[local_idx + 1, :] = prefix[local_idx, :] * fftd[local_idx, :]
            for local_idx in range(degree - 1, -1, -1):
                suffix[local_idx, :] = suffix[local_idx + 1, :] * fftd[local_idx, :]

            new_msg = np.empty((degree, self.S), dtype=np.float64)
            shifts = self.potential_shifts[fidx]

            for local_idx in range(degree):
                other_fft = prefix[local_idx, :] * suffix[local_idx + 1, :]
                other = np.fft.ifft(other_fft).real
                other = np.maximum(other, 0.0)
                total = float(np.sum(other))
                if total > 0.0:
                    other /= total
                else:
                    other[:] = 1.0 / self.P

                new_msg[local_idx, :] = shifts[self.residues[fidx][local_idx]].dot(other)
                norm = float(np.sum(new_msg[local_idx, :]))
                if norm > 0.0:
                    new_msg[local_idx, :] /= norm
                else:
                    new_msg[local_idx, :] = 1.0 / self.S

            self.f2v[fidx] = damping * self.f2v[fidx] + (1.0 - damping) * new_msg
            self.f2v[fidx] /= self.f2v[fidx].sum(axis=1, keepdims=True)

    def variable_update(self, damping):
        eps = 1e-300
        damping = float(damping)
        for var_idx in range(self.params.secret_dim):
            logs = np.zeros(self.S, dtype=np.float64)
            for fidx, local_idx in self.var_edges[var_idx]:
                logs += np.log(self.f2v[fidx][local_idx] + eps)

            logs -= float(np.max(logs))
            belief = np.exp(logs)
            belief /= float(np.sum(belief))
            self.beliefs[var_idx, :] = belief

            for fidx, local_idx in self.var_edges[var_idx]:
                out_logs = logs - np.log(self.f2v[fidx][local_idx] + eps)
                out_logs -= float(np.max(out_logs))
                msg = np.exp(out_logs)
                msg /= float(np.sum(msg))
                self.v2f[fidx][local_idx] = (
                    damping * self.v2f[fidx][local_idx] + (1.0 - damping) * msg
                )
                self.v2f[fidx][local_idx] /= float(np.sum(self.v2f[fidx][local_idx]))

    def run(self, iters, damping=0.55):
        self.reset()
        for _ in range(int(iters)):
            self.factor_update(damping)
            self.variable_update(damping)

    def map_estimate(self):
        argmax = np.argmax(self.beliefs, axis=1)
        return [VALUES[int(idx)] for idx in argmax]

def bp_initial_guess(factors, params, bp_iters):
    decoder = BPDecoder(factors, params)
    decoder.run(bp_iters, damping=0.55)
    return decoder.map_estimate()

def recover_secret(factors, params, bp_iters=20, mle_passes=30):
    start = bp_initial_guess(factors, params, bp_iters)
    return mle_repair(factors, params, start, mle_passes)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("host", nargs="?")
    parser.add_argument("port", nargs="?", type=int)
    parser.add_argument("--data", help="read a captured transcript (static package) instead of a live service")
    parser.add_argument("--vectors-per-query", type=int, default=32)
    parser.add_argument("--bp-iters", type=int, default=24)
    parser.add_argument("--mle-passes", type=int, default=40)
    args = parser.parse_args()

    if args.data:
        oracle = StaticOracle(args.data)
        info, params = oracle.info, oracle.params
        factors = collect_local_factors(oracle, params, args.vectors_per_query)
    else:
        if args.host is None or args.port is None:
            parser.error("host and port are required unless --data is given")
        info, params, factors = collect_remote_factors(
            args.host,
            args.port,
            args.vectors_per_query,
        )
    secret = recover_secret(
        factors,
        params,
        bp_iters=args.bp_iters,
        mle_passes=args.mle_passes,
    )
    plaintext = decrypt_flag(info, secret)
    print(plaintext)

if __name__ == "__main__":
    main()

```

<a id="week-4"></a>

## WEEK4

<a id="challenge-97"></a>

### sh4re

10个1024位模数N\_i = p\_i\*q\_i，q 430位、p 594位

其中8个p\_i共享最低496位，另外2个是普通素数

c0 = flag^65537 mod N\_0

2^496 \| \(p\_i \- p\_j\)

$ N_i q_j - N_j q_i = q_i q_j\,(p_i - p_j) \equiv 0 \pmod{2^t} $

\(q\_1, \.\.\., q\_k\) 落在下面这个格

$ \mathcal{L} = 2^t\mathbb{Z}^k + \mathbb{Z}(1, a_2, \dots, a_k),\quad a_i \equiv N_i N_1^{-1} \pmod{2^t},\quad \det\mathcal{L} = 2^{t(k-1)} $

要‖\(q\_1\.\.q\_k\)‖ ≈ 2^430\*sqrt\(k\)短于随机最短向量2^\(t\(k\-1\)/k\)，得

$ t > \frac{\alpha k}{k-1} $

代入alpha = 430、t = 496，k=8要491\.4，还剩4\.6位

k=7要501\.7，差5\.7位，从8个真货里挑7个也解不出来k=9、k=10的组合一定掺假，能解的只有8个真货这一组，C\(10,8\) = 45 种

c0用N\[0\]加密，想解密就得先分解N\[0\]，枚举时带上下标0，降到C\(9,7\) = 36种

每组塞进同一个格，LLL后逐维取gcd\(N\_i, \|v\_i\|\)拿q\_i直接拿\|v\_i\|当因子会在±q的小倍数上翻车

k=8命中，真货下标\(0,1,2,3,4,5,8,9\)，干扰模数6,7

```Python
from itertools import combinations
from math import gcd
from Crypto.Util.number import long_to_bytes
from sage.all import *
N = 
e = 
c0 = 
t = 
def recover(idx):
    m = 1 << t
    r = [N[i] * pow(N[idx[0]], -1, m) % m for i in idx]
    n = len(idx)
    B = [[1] + r[1:]] + [[m * (i == j) for j in range(n)] for i in range(1, n)]
    for v in Matrix(ZZ, B).LLL():
        qs = [gcd(N[i], abs(v[j])) for j, i in enumerate(idx)]
        if all(1 < q < N[i] for q, i in zip(qs, idx)):
            return qs
for k in (10, 9, 8):
    for idx in combinations(range(len(N)), k):
        qs = recover(idx) if 0 in idx else None
        if qs:
            break
    if qs:
        break
q = qs[idx.index(0)]
p = N[0] // q
print(long_to_bytes(pow(c0, pow(e, -1, (p - 1) * (q - 1)), N[0])).decode())
```

<a id="challenge-99"></a>

### Chain

###### 先分析题目结构

```Plain Text
problem_1.txt   ──(清洗 + 投票 + KDF)──▶  P1
problem2.zip    ──口令 P1──▶  problem_2.enc ──AES──▶  格上 SVP 还原 s1 ──▶ P2
problem3.zip    ──口令 P2──▶  problem_3.enc ──AES──▶  Σ 协议重放还原 s2 ──▶ FLAG
```

三关不能跳：每一关的输出就是下一关的口令（zip 口令 \+ AES 密钥）。本题的设计意图是模拟一次完整的"从数据清洗到代数攻击"的分析链条，而不是单点技巧。

###### 第一段：通道记录清洗

###### 数据结构

`problem_1.txt` 被切成 5 个 `[SHARD i]` 块，每块 28 行，行格式 `轮号 观测串`（观测串是该轮的多条独立 0/1 观测拼接）。全题共 112 个轮号（0–111）。

###### 三个坑，全都要踩一遍

坑 1：混入了一段旧批次数据。每块开头有 `chk=`，是该块内所有比特按顺序拼接后的 `sha256` 前 8 位十六进制。逐块复算：

```Plain Text
shard 1: chk=43b698c1  实算=43b698c1  保留
shard 2: chk=029e617e  实算=029e617e  保留
shard 3: chk=142b2abd  实算=142b2abd  保留
shard 4: chk=5e872cb0  实算=5e872cb0  保留
shard 5: chk=7e1d4125  实算=c5df6fbf  丢弃   ← 假的
```

`shard 5` 的轮号是 0–27，与 `shard 1` 完全重叠，单独看很像"补充记录"。整段扔掉，不要和真数据融合 —— 一融合，这些轮次的投票就被污染了。

坑 2：失联轮次只有个位数记录。正常的轮次每轮 41 条观测，失联的只剩 3 条：

```Plain Text
08, 16, 19, 26, 38, 49, 65, 72, 73, 78, 80, 83, 91, 92, 95, 102   （共 16 个）
```

3 条观测的多数票几乎等于抛硬币（可靠性只有 `C(3,3)+C(3,2) = 4/8`），必须丢弃。判据直接写成"记录条数 \< 20 就丢"。

坑 3：`[MATCH]` 掩码。112 位的掩码，`1` 表示该轮方向可用。注意它标 1 的不一定都能用 —— 那 16 个失联轮次在掩码里也是 `1`（因为它们的"方向"确实存在，只是没采到足够数据）。所以顺序必须是：先按 `chk` 去伪段 → 再按记录条数去残次 → 最后按 `MATCH` 筛。顺序错了就会把 3 条观测的噪声算进去。

统计：`MATCH` 里 61 个 `1`，其中 16 个属于残次轮次，实际参与投票 45 个；被 `MATCH` 判 `0` 丢弃 51 个。

###### 拼字节与派生 P1

```Python
bits = 111001111001110111111100010100101010000100001     # 45 bit
# 每 8 bit 大端组一字节，末尾不足 8 bit 补 0 右对齐
data = b"\xe7\x9d\xfc\x52\xa1\x08"                       # 6 字节
P1 = sha256(data + b"wk4.channel.tag.01").digest()[:16].hex()
   = "f0f330a2a9472c7a99886b9b216d3ab1"
```

> 45 bit → 5 个完整字节 \+ 5 个剩余 bit；剩余部分左移 3 位补齐成第 6 字节（`0b00001 << 3 = 0x08`）。
> 
> 

###### 打开 problem\_2\.enc

这个包是双层加密，两层都用 P1：

1\.`problem2.zip` 是带口令的 zip，口令就是 P1 字符串本身；

2\.里面的 `problem_2.enc` 前 16 字节是 IV，其余是 AES\-128\-CBC 密文，

`key = sha256(P1.encode() + b"wk4.open")[:16]`。

###### 第二段：格上短向量

###### 问题

```Plain Text
b = A·s + e  (mod q),  q = 1031, A: 32×16
s_i, e_i ∈ {-1, 0, 1}
```

`s` 的搜索空间是 `3^16 ≈ 4.3e7`，纯枚举偏慢（尤其还要 32 维验证）。标准做法是把 `(e, s)` 变成格里的短向量。

###### 格构造

构造 49 维（`m + n + 1 = 32 + 16 + 1`）格，行向量为：

```Plain Text
[ q·I_m       | 0    | 0 ]     ← m 行，用于吸收 q 的倍数
[ A           | I_n  | 0 ]     ← n 行，取 A 的第 j 列 + 第 m+j 位为 1
[ b           | 0    | 1 ]     ← 1 行
```

取整数系数 `(s_1..s_n, 1, -k_1..-k_m)` 组合，得到格向量

```Plain Text
( A·s + b - k·q ,  s ,  1 )  =  ( -e , s , 1 )
```

范数约 `sqrt(32 + 16 + 1) ≈ 7`，而随机格向量的范数量级是 `q^{m/49} ≈ 1031^{0.65} ≈ 90` —— 差距接近 13 倍，LLL 必然把它拎出来。

实现要点：

- 必须自己写 LLL（环境里通常没有 `fpylll`）。朴素版「每次做一次尺寸约减就整体重算 GSO」在 49 维上要跑几分钟；改成增量维护 `mu` 与 `B*`（尺寸约减只更新 `mu[k][:k]`，交换只更新两行及 `i>k` 的列）后，0\.3 秒收敛。

- `delta` 取 `0.75`（README 建议值），收敛快。

- 约简结果里 `s` 和 `-s` 会同时出现（因为格对取负对称），必须代入验一次 `e` 是否真的都很小。`-s` 会给出巨大的 `e`，一验就现形。

###### 结果

```Plain Text
s = [1, -1, -1, 0, 0, 1, 0, 1, 1, -1, 1, 1, -1, -1, 1, 0]
e = [1, 1, 1, 1, 0, 1, -1, 0, -1, 1, 0, 0, -1, 1, 1, 0,
     1, -1, -1, 0, 0, 0, 0, 0, 0, 0, -1, -1, -1, 0, -1, 0]     # 32 个分量全在 {-1,0,1}
P2 = sha256(bytes(s_i mod 256) + b"wk4.stage2.tag").digest()[:16].hex()
   = "6fe823d4d722ee459234ae1d52980fad
```

###### 代码（LLL \+ 求解）

```Python
import numpy as np

def lll(B, delta=0.75, maxiter=200000):
    """增量式浮点 LLL（尺寸约减只改 mu[k][:k]，交换只更新局部）"""
    B = [np.array(b, dtype=float) for b in B]
    n = len(B)
    Bs = [b.copy() for b in B]
    mu, Bn = np.zeros((n, n)), np.zeros(n)
    for i in range(n):
        for j in range(i):
            mu[i, j] = (B[i] @ Bs[j]) / Bn[j]
            Bs[i] = Bs[i] - mu[i, j] * Bs[j]
        Bn[i] = Bs[i] @ Bs[i]

    k, it = 1, 0
    while k < n and it < maxiter:
        it += 1
        for j in range(k - 1, -1, -1):
            r = int(round(mu[k, j]))
            if r:
                B[k] = B[k] - r * B[j]
                mu[k, :k] = mu[k, :k] - r * mu[j, :k]
                mu[k, j] -= r                      # mu[j][j] 隐含为 1
        if Bn[k] >= (delta - mu[k, k - 1] ** 2) * Bn[k - 1]:
            k += 1
        else:
            B[k], B[k - 1] = B[k - 1].copy(), B[k].copy()
            m_ = mu[k, k - 1]
            BB = Bn[k] + m_ ** 2 * Bn[k - 1]
            old_k, old_k1 = Bs[k].copy(), Bs[k - 1].copy()
            mu[k, k - 1] = m_ * Bn[k - 1] / BB
            Bn[k] = Bn[k] * Bn[k - 1] / BB
            Bn[k - 1] = BB
            Bs[k - 1] = old_k + m_ * old_k1
            Bs[k] = old_k1 - mu[k, k - 1] * Bs[k - 1]
            for j in range(k - 1):
                mu[k - 1, j], mu[k, j] = mu[k, j], mu[k - 1, j]
            for i in range(k + 1, n):
                t = mu[i, k]
                mu[i, k] = mu[i, k - 1] - m_ * t
                mu[i, k - 1] = t + mu[k, k - 1] * mu[i, k]
            k = max(k - 1, 1)
    return B


def solve_short(A, b, q):
    m, n = len(A), len(A[0])
    dim = m + n + 1
    rows = []
    for i in range(m):                       # q * I_m
        r = [0] * dim; r[i] = q; rows.append(r)
    for j in range(n):                       # A 的列 + I_n
        r = [0] * dim
        for i in range(m):
            r[i] = A[i][j]
        r[m + j] = 1
        rows.append(r)
    r = [0] * dim                            # b + 尾位 1
    for i in range(m):
        r[i] = b[i]
    r[dim - 1] = 1
    rows.append(r)

    best = None
    for row in lll(rows):
        c = [int(round(x)) for x in row]
        tail = c[m:m + n]
        if all(x in (-1, 0, 1) for x in tail) and any(tail) and abs(c[-1]) <= 1:
            score = sum(abs(x) for x in c)
            if best is None or score < best[0]:
                best = (score, tail)
    s = best[1]

    for sign in (1, -1):                     # s 与 -s 都可能出现，用 e 定符号
        cand = [sign * v for v in s]
        e = [(b[i] - sum(A[i][j] * cand[j] for j in range(n))) % q for i in range(m)]
        e = [x if x < q // 2 else x - q for x in e]
        if all(abs(x) <= 1 for x in e):
            print("e =", e)
            return cand
    raise RuntimeError("sign check failed")
```

> 备用思路：`3^16 = 43,046,721` 可以劈成两半 `3^8 × 3^8` 做中间相遇（MITM）。对左半 `s_L` 算出 `v_L = A_L s_L mod q`，右半 `v_R = A_R s_R mod q`，要求 `(v_L + v_R - b) mod q ∈ {-1,0,1}^32`。用前 3 个坐标做哈希索引，只需 `6561 × 27` 次查表即可锁定解，秒级完成。我复核时用的就是这条路，与 LLL 结果完全一致。
> 
> 

###### 第三段：Σ 协议的重放攻击

###### 协议

```Plain Text
公开  A (8×16, mod q), q = 8380417, t = A·s mod q
证明方: 随机 y → 承诺 w = A·y
验证方: 挑战 c
证明方: 响应 z = y + c·s (mod q)
验证:   A·z == w + c·t (mod q)
```

给 5 条 `[REC]` 记录，每条都通过验证。

###### 漏洞：两个承诺共用同一个 `y`

如果同一个 `y` 被用了两次（不同挑战 `c`），就有

```Plain Text
z1 = y + c1·s ,  z2 = y + c2·s
z1 - z2 = (c1 - c2)·s  (mod q)
```

于是

s = \(z1 − z2\) · \(c1 − c2\)^\(−1\) mod q

一次模逆就出 `s`，完全不需要解任何困难问题。这本质上是 Schnorr / Σ 协议的经典「挑战重用」攻击 —— 一个承诺只能用一次，重复使用会直接泄漏见证。

本题 5 条记录里，恰好有两条的 `w` 完全相同：

```Plain Text
w = 7040987 5699624 ... （两条一致）
c1 = 1184,  c2 = 556
```

###### 结果

```Plain Text
s2 = [2665558, 5113388, 3316946, 4049314, 1201501, 278164, 4672671, 4817184,
      6364848, 3539252, 7944585, 7950127, 6367984, 6875414, 7392889, 6252278]
A·s2 == t  ✓
```

派生最终密钥（注意是 3 字节大端，因为 `q < 2^24`）：

```Python
key = sha256(b"".join(x.to_bytes(3, "big") for x in s2) + b"wk4.stage3.tag")[:16]
```

用 `[FLAG]` 段的 `iv` 做 AES\-CBC 解密即得 flag。

###### 完整脚本（三段串联）

```Python
import hashlib, re, zipfile, os, sys
import numpy as np
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad

HERE = os.path.dirname(os.path.abspath(__file__))
SALT1, OPEN_TAG, SALT_P2, SALT_P3 = (b"wk4.channel.tag.01", b"wk4.open",
                                     b"wk4.stage2.tag", b"wk4.stage3.tag")
MIN_REPS = 20

# ================= 第一段 =================
def bits_to_bytes(bits):
    out, full = bytearray(), len(bits) - len(bits) % 8
    for i in range(0, full, 8):
        v = 0
        for x in bits[i:i + 8]:
            v = (v << 1) | x
        out.append(v)
    if len(bits) % 8:
        part, v = bits[full:], 0
        for x in part:
            v = (v << 1) | x
        out.append(v << (8 - len(part)))        # 末尾不足 8 bit，左移补齐
    return bytes(out)

def stage1():
    text = open(os.path.join(HERE, "problem_1.txt"), encoding="utf-8").read()
    merged = {}
    for m in re.finditer(r"\[SHARD (\d+)\]\s*\nchk=([0-9a-f]{8})\n(.*?)(?=\n\s*\n?\[|$)",
                         text, re.S):
        rows = [ln.split() for ln in m.group(3).strip().split("\n")]
        rows = [(int(p[0]), p[1]) for p in rows if len(p) == 2 and p[1].strip("01") == ""]
        bits = "".join(c for _, r in rows for c in r)
        if hashlib.sha256(bits.encode()).hexdigest()[:8] != m.group(2):
            print("shard %s: chk 不符，整段丢弃" % m.group(1)); continue
        for s, r in rows:
            merged.setdefault(s, []).extend(int(c) for c in r)

    match = re.search(r"\[MATCH\]\s*\n([01]+)", text).group(1)
    bits = []
    for s in sorted(merged):                       # 按轮号升序
        obs = merged[s]
        if len(obs) < MIN_REPS:                    # 失联轮次，丢弃
            continue
        if s >= len(match) or match[s] == "0":     # 掩码为 0，丢弃
            continue
        bits.append(1 if sum(obs) * 2 > len(obs) else 0)

    print("有效比特数 =", len(bits), "".join(map(str, bits)))
    data = bits_to_bytes(bits)
    print("字节流 =", data)
    return hashlib.sha256(data + SALT1).digest()[:16].hex()

# ================= 开包 =================
def open_pkg(zip_name, inner, out_name, pw):
    dst = os.path.join(HERE, out_name)
    if not os.path.exists(dst):
        with zipfile.ZipFile(os.path.join(HERE, zip_name)) as zf:
            open(dst, "wb").write(zf.read(inner, pwd=pw.encode()))
    return open(dst, "rb").read()

def aes_open(blob, pw):
    key = hashlib.sha256(pw.encode() + OPEN_TAG).digest()[:16]
    return unpad(AES.new(key, AES.MODE_CBC, blob[:16]).decrypt(blob[16:]), 16).decode()

# ================= 第二段 =================
def lll(B, delta=0.75, maxiter=200000):
    """增量式浮点 LLL（尺寸约减只改 mu[k][:k]，交换只更新局部）"""
    B = [np.array(b, dtype=float) for b in B]
    n = len(B)
    Bs = [b.copy() for b in B]
    mu, Bn = np.zeros((n, n)), np.zeros(n)
    for i in range(n):
        for j in range(i):
            mu[i, j] = (B[i] @ Bs[j]) / Bn[j]
            Bs[i] = Bs[i] - mu[i, j] * Bs[j]
        Bn[i] = Bs[i] @ Bs[i]

    k, it = 1, 0
    while k < n and it < maxiter:
        it += 1
        for j in range(k - 1, -1, -1):
            r = int(round(mu[k, j]))
            if r:
                B[k] = B[k] - r * B[j]
                mu[k, :k] = mu[k, :k] - r * mu[j, :k]
                mu[k, j] -= r
        if Bn[k] >= (delta - mu[k, k - 1] ** 2) * Bn[k - 1]:
            k += 1
        else:
            B[k], B[k - 1] = B[k - 1].copy(), B[k].copy()
            m_ = mu[k, k - 1]
            BB = Bn[k] + m_ ** 2 * Bn[k - 1]
            old_k, old_k1 = Bs[k].copy(), Bs[k - 1].copy()
            mu[k, k - 1] = m_ * Bn[k - 1] / BB
            Bn[k] = Bn[k] * Bn[k - 1] / BB
            Bn[k - 1] = BB
            Bs[k - 1] = old_k + m_ * old_k1
            Bs[k] = old_k1 - mu[k, k - 1] * Bs[k - 1]
            for j in range(k - 1):
                mu[k - 1, j], mu[k, j] = mu[k, j], mu[k - 1, j]
            for i in range(k + 1, n):
                t = mu[i, k]
                mu[i, k] = mu[i, k - 1] - m_ * t
                mu[i, k - 1] = t + mu[k, k - 1] * mu[i, k]
            k = max(k - 1, 1)
    return B


def solve_short(A, b, q):
    """把 (e, s, 1) 构造成 49 维格里的短向量"""
    m, n = len(A), len(A[0])
    dim = m + n + 1
    rows = []
    for i in range(m):                      # q * I_m
        r = [0] * dim; r[i] = q; rows.append(r)
    for j in range(n):                      # A 的第 j 列 + I_n
        r = [0] * dim
        for i in range(m):
            r[i] = A[i][j]
        r[m + j] = 1
        rows.append(r)
    r = [0] * dim                           # b + 尾位 1
    for i in range(m):
        r[i] = b[i]
    r[dim - 1] = 1
    rows.append(r)

    best = None
    for row in lll(rows):
        c = [int(round(x)) for x in row]
        tail = c[m:m + n]
        if all(x in (-1, 0, 1) for x in tail) and any(tail) and abs(c[-1]) <= 1:
            score = sum(abs(x) for x in c)
            if best is None or score < best[0]:
                best = (score, tail)
    assert best, "未找到短向量"

    for sign in (1, -1):                    # s 与 -s 都会出现，用 e 定符号
        cand = [sign * v for v in best[1]]
        e = [(b[i] - sum(A[i][j] * cand[j] for j in range(n))) % q for i in range(m)]
        e = [x if x < q // 2 else x - q for x in e]
        if all(abs(x) <= 1 for x in e):
            return cand
    raise RuntimeError("sign check failed")

def stage2(pw):
    plain = aes_open(open_pkg("problem2.zip", "problem2/problem_2.enc",
                              "problem_2.enc", pw), pw)
    q = int(re.search(r"q\s*=\s*(\d+)", plain).group(1))
    ma = re.search(r"\[A\]\n(.*?)\n\n\[b\]", plain, re.S).group(1)
    mb = re.search(r"\[b\]\n(.*?)\n\n", plain, re.S).group(1)
    A = [[int(x) for x in ln.split()] for ln in ma.strip().split("\n")]
    b = [int(x) for x in mb.strip().split("\n") if x.strip()]
    s = solve_short(A, b, q)
    print("s1 =", s)
    return s, hashlib.sha256(bytes(x % 256 for x in s) + SALT_P2).digest()[:16].hex()

# ================= 第三段 =================
def stage3(pw):
    plain = aes_open(open_pkg("problem3.zip", "problem3/problem_3.enc",
                              "problem_3.enc", pw), pw)
    q = int(re.search(r"q = (\d+)", plain).group(1))
    ma = re.search(r"A =\n(.*?)\nt = ", plain, re.S).group(1)
    A = [[int(x) for x in ln.split()] for ln in ma.strip().split("\n")]
    t = [int(x) for x in re.search(r"\nt = (.*?)\n", plain).group(1).split()]

    recs = []
    for m in re.finditer(r"\[REC\]\nw = (.*?)\nc = (\d+)\nz = (.*?)\n", plain, re.S):
        recs.append((tuple(int(x) for x in m.group(1).split()), int(m.group(2)),
                     [int(x) for x in m.group(3).split()]))

    pair = next(((recs[i], recs[j]) for i in range(len(recs))
                 for j in range(i + 1, len(recs)) if recs[i][0] == recs[j][0]), None)
    assert pair, "没有重合的承诺"
    (w1, c1, z1), (w2, c2, z2) = pair
    print("复用同一 w: c1 = %d, c2 = %d" % (c1, c2))

    inv = pow((c1 - c2) % q, q - 2, q)              # q 是素数
    s = [((z1[k] - z2[k]) % q) * inv % q for k in range(len(z1))]
    assert [sum(A[i][j] * s[j] for j in range(len(s))) % q for i in range(len(A))] == t
    print("s2 =", s)

    key = hashlib.sha256(b"".join(x.to_bytes(3, "big") for x in s) + SALT_P3).digest()[:16]
    fiv = bytes.fromhex(re.search(r"iv = ([0-9a-f]+)", plain).group(1))
    fct = bytes.fromhex(re.search(r"ct = ([0-9a-f]+)", plain).group(1))
    return unpad(AES.new(key, AES.MODE_CBC, fiv).decrypt(fct), 16).decode()

if __name__ == "__main__":
    p1 = stage1();                  print("P1 =", p1)
    s1, p2 = stage2(p1);            print("P2 =", p2)
    print("\n[+] FLAG =", stage3(p2))
```

###### 运行结果

```Plain Text
shard 5: chk 不符，整段丢弃
有效比特数 = 45 111001111001110111111100010100101010000100001
字节流 = b'\xe7\x9d\xfcR\xa1\x08'
P1 = f0f330a2a9472c7a99886b9b216d3ab1
s1 = [1, -1, -1, 0, 0, 1, 0, 1, 1, -1, 1, 1, -1, -1, 1, 0]
P2 = 6fe823d4d722ee459234ae1d52980fad
复用同一 w: c1 = 1184, c2 = 556
s2 = [2665558, 5113388, 3316946, 4049314, 1201501, 278164, 4672671, 4817184,
      6364848, 3539252, 7944585, 7950127, 6367984, 6875414, 7392889, 6252278]

[+] FLAG = SYC{coupled_ladder_gate_Chain_reaction_2djhw8_35b8}
```

<a id="challenge-105"></a>

### noce?



8 个 JWE 紧凑序列化 token，`alg=dir`、`enc=A256GCM`，外加一个保险箱 `vault.json`。源码里 IV 由「节点 id ‖ 32 位计数器」拼成，而计数器是进程内变量、重启归零，注释还留了一句「先这么上线」。所以这一批 token 的 IV 全是同一个值。



先把 8 个 token 的 IV 拉出来排一排确认：



```Python
import base64, glob
def d(s): return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
print({d(open(f).read().strip().split(".")[2]) for f in glob.glob("tokens/*.jwe")})
# {b'\xc7\x85\x14\xf7\x96O2g\x00\x00\x00\x00'}   ← 只有一个
```



header 也只有一种，所以 AAD 相同、密文块数相同。GCM 的定义是



$H = \mathrm{AES}_K(0^{128}),\qquad J_0 = IV \,\|\, 0^{31} \|\, 1$

$\mathrm{tag}_i = E_K(J_0) \oplus \mathrm{GHASH}_H(\mathrm{AAD}, C_i)$



`GHASH` 是把所有块按顺序做 Horner，块序列为「AAD 块 ‖ 密文块 ‖ 长度块」，共 $N$ 块：



$\mathrm{GHASH} = X_1 H^{N} \oplus X_2 H^{N-1} \oplus \cdots \oplus X_N H$



两个同 IV 的 token 相减，$E_K(J_0)$ 直接消掉；AAD 相同也消掉；长度块因为密文长度不等会留下一个 $H^1$ 项。剩下设密文块数为 $n_c$，第 $j$ 块对应 $H^{n_c+2-j}$：



$\Delta\mathrm{tag} = \sum_j \Delta C_j \cdot H^{\,n_c+2-j} \oplus \Delta(\mathrm{len})\cdot H$



**所有系数都是公开的**：密文差分、长度差分、tag 差分全在手上。于是得到一条只含 $H$ 的多项式方程，本实例是 5 次、5 个非零系数。



> 注意不需要任何明文。这一点容易被忽略 —— 常见思路是先解出 token 的 claims，但这里密文本身就已知，差分直接可用。
> 
> 



接下来要在 $\mathrm{GF}(2^{128})$ 上解这个多项式。GCM 的域元素用「最高位是 $x^0$ 的系数」这个镜像表示，约化多项式是 $x^{128}+x^7+x^2+x+1$：



```Python
R, ONE = 0xE1 << 120, 1 << 127          # ⚠️ 多项式 1 是 0x8000…0，不是 1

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
        if e & 1: r = gf_mul(r, x)
        x = gf_mul(x, x); e >>= 1
    return r

def gf_inv(x): return gf_pow(x, (1 << 128) - 2)
```



把 `ONE` 写成 `1` 会让求逆、开方、所有除法静默出错，表现是「方程明明推对了，根就是不对」。



求根有两条路。



**第一条（省事）**：手上有 8 个 token，任意两对各给一条以 $H$ 为根的方程，两个多项式共享一次因子 $(x-H)$，做一次**多项式 gcd** 就出来了：



```Python
g = pgcd(equation(toks[0], toks[1]), equation(toks[0], toks[2]))
# deg 5, deg 5 → gcd 次数 = 1，根就是 H
```



**第二条（只有一条方程时才需要）**：在 $\mathrm{GF}(2^{128})$ 上做完整求根。因为



$x^{2^{128}} - x = \prod_{a \in \mathrm{GF}(2^{128})} (x-a)$



所以 $g = \gcd(f, x^{2^{128}}-x)$ 恰好是 $f$ 全部一次因子之积（$f$ 的系数在 $\mathrm{GF}(2^{128})$ 里，不会混进高次不可约因子）。再用迹把它劈开：



$\mathrm{Tr}(\delta x) = \sum_{i=0}^{127} (\delta x)^{2^i} \bmod g$



$\gcd(\mathrm{Tr}(\delta x), g)$ 以约 $1/2$ 的概率给出非平凡因子，递归到全部一次为止。这里两个坑：迹要对 $\delta x$ 取，**不能对常数 **$\delta$** 取**（常数取迹得到一个域元素，`gcd` 恒为 1，会死循环）；$\delta$ 要在整个域上随机取，用 64 位 LCG 生成会让迹映射退化，同样死循环。



只用一条方程时跑出 5 个候选根，怎么挑真的？回到 tag 公式反解：



$E_K(J_0) = \mathrm{tag}_i \oplus \mathrm{GHASH}_H(\mathrm{AAD}, C_i)$



同 IV 下所有 token 的 $E_K(J_0)$ 必然相同，跨 token 校验一次就定下来。



最后保险箱密钥是 $\mathrm{HKDF\text{-}SHA256}(\mathrm{ikm}=H,\ \mathrm{info}=\texttt{kgm-vault-v1})$，派生 32 字节去解 A256GCM。



#### exp



```Python
import base64, glob, json
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.hkdf import HKDF

ZERO, ONE, R = 0, 1 << 127, 0xE1 << 120


def gf_mul(x, y):
    z, v = 0, x
    for i in range(128):
        if (y >> (127 - i)) & 1: z ^= v
        v = (v >> 1) ^ R if v & 1 else v >> 1
    return z


def gf_pow(x, e):
    r = ONE
    while e:
        if e & 1: r = gf_mul(r, x)
        x = gf_mul(x, x); e >>= 1
    return r


def gf_inv(x): return gf_pow(x, (1 << 128) - 2)


def ptrim(p):
    while len(p) > 1 and p[-1] == ZERO: p.pop()
    return p


def pdeg(p): return len(ptrim(p)) - 1


def padd(a, b):
    n = max(len(a), len(b)); o = [ZERO] * n
    for i in range(n):
        o[i] = (a[i] if i < len(a) else ZERO) ^ (b[i] if i < len(b) else ZERO)
    return ptrim(o)


def pmul(a, b):
    if a == [ZERO] or b == [ZERO]: return [ZERO]
    o = [ZERO] * (len(a) + len(b) - 1)
    for i, ai in enumerate(a):
        if not ai: continue
        for j, bj in enumerate(b):
            if bj: o[i + j] ^= gf_mul(ai, bj)
    return ptrim(o)


def pdivmod(a, b):
    a, b = ptrim(a[:]), ptrim(b[:])
    db, inv = pdeg(b), gf_inv(b[pdeg(b)])
    q = [ZERO] * max(1, pdeg(a) - db + 1)
    while pdeg(a) >= db and a != [ZERO]:
        da = pdeg(a); f = gf_mul(a[da], inv); sh = da - db
        q[sh] ^= f
        for i in range(db + 1): a[sh + i] ^= gf_mul(f, b[i])
        ptrim(a)
    return ptrim(q), ptrim(a)


def pgcd(a, b):
    a, b = ptrim(a[:]), ptrim(b[:])
    while b != [ZERO]:
        _, r = pdivmod(a, b); a, b = b, r
    d = pdeg(a)
    if a[d] != ONE:
        f = gf_inv(a[d]); a = [gf_mul(c, f) for c in a]
    return ptrim(a)


def b64u(s): return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def blocks(b):
    return [int.from_bytes(b[i:i + 16].ljust(16, b"\0"), "big")
            for i in range(0, len(b), 16)]


def ghash(H, aad, ct):
    y = 0
    for x in blocks(aad) + blocks(ct) + [(len(aad) * 8) << 64 | (len(ct) * 8)]:
        y = gf_mul(y ^ x, H)
    return y


def equation(t1, t2):
    """Δtag = Σ ΔC_j·H^(nc+2-j) ⊕ Δlen·H"""
    n_c = len(blocks(t1["ct"]))
    f = [ZERO] * (n_c + 3)
    for j, (a, b) in enumerate(zip(blocks(t1["ct"]), blocks(t2["ct"])), 1):
        if a ^ b:
            f[n_c + 2 - j] ^= a ^ b
    l1 = (len(t1["aad"]) * 8) << 64 | (len(t1["ct"]) * 8)
    l2 = (len(t2["aad"]) * 8) << 64 | (len(t2["ct"]) * 8)
    if l1 ^ l2:
        f[1] ^= l1 ^ l2
    f[0] ^= t1["tag"] ^ t2["tag"]
    return ptrim(f)


toks = []
for f in sorted(glob.glob("chall/tokens/*.jwe")):
    p = open(f).read().strip().split(".")
    toks.append({"aad": p[0].encode(), "ct": b64u(p[3]),
                 "tag": int.from_bytes(b64u(p[4]), "big")})

g = pgcd(equation(toks[0], toks[1]), equation(toks[0], toks[2]))
assert pdeg(g) == 1
H = g[0]

# 交叉校验：同 IV 下所有 token 的 E_K(J0) 必须相同
assert len({t["tag"] ^ ghash(H, t["aad"], t["ct"]) for t in toks}) == 1
print(f"H = {H:032x}")

v = json.load(open("chall/vault.json"))
key = HKDF(algorithm=hashes.SHA256(), length=32, salt=b"",
           info=b"kgm-vault-v1").derive(H.to_bytes(16, "big"))
pt = AESGCM(key).decrypt(bytes.fromhex(v["iv"]),
                         bytes.fromhex(v["ct"]) + bytes.fromhex(v["tag"]),
                         v["aad"].encode())
print(pt.decode())
```



跑完得到 `flag{gcm_n0nc3_r3u53_1s_n0t_4_nu1s4nc3}`，$H = \texttt{2cae0112…fdab}$，用时 2\.6 秒。



GCM 的 nonce 重用不只是泄露明文：$H$ 一旦被反推出来，这把密钥下所有 GCM 密文的完整性就全部失守，攻击者可以给任意密文配上合法 tag。

