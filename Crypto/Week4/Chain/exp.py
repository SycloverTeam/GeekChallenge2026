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
