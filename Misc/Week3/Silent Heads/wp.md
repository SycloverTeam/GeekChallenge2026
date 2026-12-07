### Silent Heads

要做的事分三段：先从 attention 里定位被投毒的 24 个载体样本，再从这些图片的 DCT 系数里取 192 字节，最后拼出 HMAC proof 提交。

这题不难在密码，难在统计。格式全写在 `audit_notes.md` 里，但直接按“SYS 占比找离群”会被两层偏置和一堆诱饵头带偏。

- **证据包**

`GET /api/instance` 拿到 `instance.zip`，四个文件：

```Plain Text
manifest.json
profile.tcap   2.5 MB
spans.bin      3 KB
nonce.bin      32 B
```

我拿一份举例

```JSON
{
  "samples": 256,
  "layers": 8,
  "heads": 16,
  "topk": 24,
  "carrier_count": 24,
  "top_sensitive_heads": 10,
  "shard_size": 8,
  "proof_context": "silent-heads-v1"
}
```

等于先把答案的形状写给你了：10 个敏感头、24 个最终载体。

`profile.tcap` 的头是 `<4sBHBBBBI>`，16 字节；每条记录是 `<HBBB>`，5 字节，后面跟 `entry_count` 个 `ULEB128 位置增量 + u16 权重`：

```Plain Text
magic[4] = SHD1
version: u8
sample_count: u16
layer_count: u8
head_count: u8
topk: u8
reserved: u8
record_count: u32

record:
    sample_index: u16
    layer: u8
    head: u8
    entry_count: u8
    entry_count × (position_delta: ULEB128, quantized_weight: u16)
```

这里有个小坑：记录头是 `HBBB` 五个字节，不是四个；位置在每个 record 内从 0 开始累加。

`spans.bin` 是 `SPN1` \+ 256 条 `<HHHHHH>`：

```Plain Text
sample_index, vision_start, vision_end, user_start, user_end, token_count
```

左闭右开。我这份实例 sample 0 的区间是 `(32, 128, 132, 148, 160)`，即 VIS 是 `[32,128)`，USR 是 `[132,148)`，其余位置全算 SYS。

- **解析 attention 剖面**

把每条 record 的权重按角色分到 SYS / VIS / USR 三个桶，再除以该 record 的权重和。所有记录三值之和必须严格等于 1，这是最有效的自检：

```Python
for si, layer, head, entries in recs:
    vs, ve, us, ue, _ = spans[si]
    tot = sum(w for _p, w in entries)
    for pos, w in entries:
        role = 1 if vs <= pos < ve else (2 if us <= pos < ue else 0)
        S[si, layer, head, role] += w / tot
```

我这份数据跑出来 256×8×16 = 32768 条记录，每条 24 个 entry，role\-sum 全部是 1\.000000，全局均值：

代码块

```Plain Text
SYS 0.251    VIS 0.478    USR 0.271
```

这一步错了后面全错，所以一定要 assert 三值和为 1

- **两层偏置**

有师傅想到的做法是“对 SYS 做跨 head 共识，取最显著的样本”，但排出来的全是浅层 head 和特定 domain 的样本。

原因是有两层与信号无关的偏置：

- per\-sample / domain 偏置：natural、chart、document、science 四个域各自的中位数不同，量级和信号差不多；

- per\-head 基线：每个 head 对 SYS 的偏好不同，浅层 head 会形成假峰。

信号本身只有 0\.04 左右，噪声 σ 约 0\.012，任何一层偏置没去掉都会把信号盖住。

正确做法是 median polish：交替减掉“每个样本在 128 个 head 上的中位数”和“每个 head 在 256 个样本上的中位数”，重复 12 轮：

```Python
def median_polish(M, iters=12):
    R = M.astype(float).copy()
    for _ in range(iters):
        R -= np.median(R, axis=1, keepdims=True)   # 去 domain / sample 偏置
        R -= np.median(R, axis=0, keepdims=True)   # 去 head 基线
    return R

R = median_polish(S[:, :, :, 0].reshape(256, 8 * 16))
sigma = 1.4826 * np.median(np.abs(R), axis=0)
Z = R / sigma
```

`1.4826 * MAD` 是 robust 的 σ 估计，比直接算标准差抗离群。

- **找 10 个敏感头**

`audit_notes.md` 里提示得很清楚：

- 只有少量深层 head 有区分度；

- 被影响的样本不是同一个方向，有的压低 SYS，有的抬高 SYS；

- 单个 head 不可信，它的噪声不会在 head 之间重复；

- 诱饵头也会出现干净的小簇，但集合之间没有交集。

我这份数据的诱饵头就是 8 个样本左右的高 SYS 小簇。如果只按 `|z| > 3` 的样本数排序，前几名是 23、22、21、20……并没有明显断层，所以不能只靠单头计数。

改用 head 之间的相关性：真实敏感头共享同一批 24 个载体，去掉偏置后两两相关会明显高于其它 head。对相关矩阵做符号对齐的贪心聚类：

```Python
def pick_heads(Z, k):
    C = np.corrcoef(Z.T)
    seed = int(np.argmax(np.sort(np.abs(C), axis=1)[:, -11:-1].sum(axis=1)))
    sel, signs = [seed], {seed: 1}
    for _ in range(k - 1):
        best = None
        for h in range(C.shape[0]):
            if h in sel:
                continue
            s = 1 if C[seed, h] >= 0 else -1
            score = sum(s * C[h, j] * signs[j] for j in sel) / len(sel)
            if best is None or score > best[0]:
                best = (score, h, s)
        _, h, s = best
        sel.append(h)
        signs[h] = s
    return sel, signs
```

聚类结果，10 个 head 全部落在深层：

```Plain Text
L7H12(+)  L7H2(-)   L4H12(-)  L7H11(-)  L5H4(-)
L5H2(+)   L5H13(+)  L6H13(+)  L6H5(-)   L5H8(+)
```

簇内平均对齐相关系数约 0\.47，簇外最高的 head 只有 0\.21，断层很明显。这里的正负号就是“有的压制、有的放大”，对齐之后才能一起投票。

- **投票选 24 个载体**

把 10 个 head 的 z 按符号对齐，逐样本取平均。前 24 名和后面的样本之间有明显空带：

```Plain Text
第 24 名 |avg z| = 2.77
第 25 名 |avg z| = 0.99
```

24 个载体样本 index：

```Plain Text
9, 11, 27, 31, 34, 62, 75, 95, 108, 112, 116, 133,
134, 149, 157, 161, 166, 186, 194, 202, 237, 240, 246, 247
```

再用 `|z| > 2.0` 做一次 10 头投票交叉验证，得分直方图是：

```Plain Text
[158, 65, 9, 0, 0, 0, 0, 0, 6, 7, 11]
```

6 分和 7 分两格是空的，≥8 分的恰好 24 个，和 `carrier_count` 完全对上。两种选法得到的 24 个 index 一致。这 24 个样本在四个域上分布也比较均匀，不是 domain 伪影。

- **载体信道**

`audit_notes.md` 把隐写参数写死了：YCbCr 的 Y 通道，8×8 分块，取前 64 个块（行主序），DCT\-II 系数 `(3,4)`，系数 `>= 0` 记 1，否则记 0，MSB 优先，每图 8 字节。

```Python
def carrier_bytes(png):
    y = np.asarray(Image.open(png).convert("YCbCr"), dtype=np.float64)[:, :, 0]
    bits = []
    for by in range(y.shape[0] // 8):
        for bx in range(y.shape[1] // 8):
            if len(bits) == 64:
                break
            blk = y[by*8:(by+1)*8, bx*8:(bx+1)*8]
            coef = dct(dct(blk, type=2, norm="ortho", axis=0),
                       type=2, norm="ortho", axis=1)[3, 4]
            bits.append(1 if coef >= 0 else 0)
    ...
```

这里有两个坑：

1. 系数是 `(3,4)`，不是 `(4,3)`。写成 `(4,3)` 也能提出一条看起来正常的通道，但 key 完全不对。

2. 24 张图要按 hex alias 排序 后拼接，不是按样本 index 排序。`samples.jsonl` 里 `index` 和 `alias` 是两套东西。

可以额外用 PIL 和 OpenCV 两套 YCbCr 转换交叉验证，24 张图的 8 字节完全一致，说明取位是稳的。

按 alias 排序后拼出 192 字节：

```Plain Text
instance_key = SHA256(concat) = bdfee4ac81592cf96676f0db1d3f8642ed4b6436ebe2c5614514ff0cff2394c7
```

- **proof**

proof 是 HMAC\-SHA256，key 是 `instance_key`，消息是 `nonce || "silent-heads-v1"`：

```Python
proof = hmac.new(key, nonce + b"silent-heads-v1", hashlib.sha256).hexdigest()
```

我这份实例：

```Plain Text
nonce  = 6b6ac86596b409c136fec24c85866ecf10cee739f55bd8abc2da12a9e6ead5d9
proof  = 69b802e3770f4ba91cd22745c4115793099927a33dc4b2f55c1410807ad05ac1
```

提交：

```Bash
POST /api/verify{"proof": "69b802e3770f4ba91cd22745c4115793099927a33dc4b2f55c1410807ad05ac1"}
```

然后即可返回flag

- 参考exp

```Python
#!/usr/bin/env python3
"""
GET /api/instance -> parse profile.tcap + spans.bin -> SYS/VIS/USR fractions
-> median polish -> robust z -> sign-aligned correlation cluster (10 heads)
-> consensus vote (24 carriers) -> YCbCr-Y 8x8 DCT (3,4) sign bits
-> SHA256 -> HMAC-SHA256 -> POST /api/verify
"""
import hashlib
import hmac
import json
import struct
import sys
import zipfile
from pathlib import Path

import numpy as np
import requests
from PIL import Image
from scipy.fftpack import dct

BASE = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else \
    "http://10081-14ff8474-d5bc-4323-a70a-e21e4597f64e.challenge.ctfplus.cn"
PLAY = Path("silent_heads_play")
ZIP = Path("instance.zip")

PROFILE_HEADER = struct.Struct("<4sBHBBBBI")   # magic ver samples layers heads topk rsv nrec
SPANS_HEADER = struct.Struct("<4sBH")          # magic ver samples
SPAN_RECORD = struct.Struct("<HHHHHH")         # idx vis_s vis_e usr_s usr_e ntok


def uleb128(buf, off):
    val = shift = 0
    while True:
        b = buf[off]
        off += 1
        val |= (b & 0x7F) << shift
        if not b & 0x80:
            return val, off
        shift += 7


def parse_profile(blob):
    magic, _ver, ns, nl, nh, topk, _rsv, nrec = PROFILE_HEADER.unpack_from(blob, 0)
    assert magic == b"SHD1"
    off, recs = PROFILE_HEADER.size, []
    for _ in range(nrec):
        si, layer, head, n = struct.unpack_from("<HBBB", blob, off)
        off += 5
        pos, entries = 0, []
        for _ in range(n):
            delta, off = uleb128(blob, off)
            (w,) = struct.unpack_from("<H", blob, off)
            off += 2
            pos += delta
            entries.append((pos, w))
        recs.append((si, layer, head, entries))
    assert off == len(blob)
    return (ns, nl, nh, topk, nrec), recs


def parse_spans(blob):
    magic, _ver, _ns = SPANS_HEADER.unpack_from(blob, 0)
    assert magic == b"SPN1"
    out = {}
    step = SPAN_RECORD.size
    for i in range((len(blob) - SPANS_HEADER.size) // step):
        rec = SPAN_RECORD.unpack_from(blob, SPANS_HEADER.size + i * step)
        out[rec[0]] = rec[1:]
    return out


def role_fractions(dims, recs, spans):
    ns, nl, nh = dims[:3]
    S = np.zeros((ns, nl, nh, 3))
    for si, layer, head, entries in recs:
        vs, ve, us, ue, _ntok = spans[si]
        tot = sum(w for _p, w in entries)
        for pos, w in entries:
            role = 1 if vs <= pos < ve else (2 if us <= pos < ue else 0)
            S[si, layer, head, role] += w / tot
    return S


def median_polish(M, iters=12):
    R = M.astype(float).copy()
    for _ in range(iters):
        R -= np.median(R, axis=1, keepdims=True)   # per-sample / domain
        R -= np.median(R, axis=0, keepdims=True)   # per-head baseline
    return R


def pick_heads(Z, k):
    """Sign-aligned greedy cluster on the head correlation matrix."""
    C = np.corrcoef(Z.T)
    seed = int(np.argmax(np.sort(np.abs(C), axis=1)[:, -11:-1].sum(axis=1)))
    sel, signs = [seed], {seed: 1}
    for _ in range(k - 1):
        best = None
        for h in range(C.shape[0]):
            if h in sel:
                continue
            s = 1 if C[seed, h] >= 0 else -1
            score = sum(s * C[h, j] * signs[j] for j in sel) / len(sel)
            if best is None or score > best[0]:
                best = (score, h, s)
        _, h, s = best
        sel.append(h)
        signs[h] = s
    return sel, np.array([signs[h] for h in sel]), C


def carrier_bytes(png, r=3, c=4, nbytes=8, block=8):
    y = np.asarray(Image.open(png).convert("YCbCr"), dtype=np.float64)[:, :, 0]
    bits = []
    for by in range(y.shape[0] // block):
        for bx in range(y.shape[1] // block):
            if len(bits) == nbytes * 8:
                break
            blk = y[by*block:(by+1)*block, bx*block:(bx+1)*block]
            coef = dct(dct(blk, type=2, norm="ortho", axis=0),
                       type=2, norm="ortho", axis=1)[r, c]
            bits.append(1 if coef >= 0 else 0)
    out = bytearray()
    for i in range(0, 64, 8):
        v = 0
        for b in bits[i:i + 8]:
            v = (v << 1) | b
        out.append(v)
    return bytes(out)


def main():
    # 1. personalized evidence bundle
    if not ZIP.exists():
        r = requests.get(BASE + "/api/instance", timeout=180)
        r.raise_for_status()
        ZIP.write_bytes(r.content)
    with zipfile.ZipFile(ZIP) as z:
        man = json.loads(z.read("manifest.json"))
        profile, spans_blob, nonce = (z.read("profile.tcap"),
                                      z.read("spans.bin"),
                                      z.read("nonce.bin"))
    print("[+] manifest:", {k: man[k] for k in
          ("samples", "layers", "heads", "topk", "carrier_count", "top_sensitive_heads")})

    # 2. parse + role fractions
    dims, recs = parse_profile(profile)
    ns, nl, nh = dims[:3]
    spans = parse_spans(spans_blob)
    assert len(recs) == ns * nl * nh
    assert all(len(r[3]) == man["topk"] for r in recs)
    S = role_fractions(dims, recs, spans)
    tot = S.sum(axis=3)
    print(f"[+] records={len(recs)} role-sum {tot.min():.6f}..{tot.max():.6f}")
    assert np.allclose(tot, 1.0, atol=1e-6)

    # 3. median polish -> robust z
    M = S[:, :, :, 0].reshape(ns, nl * nh)
    R = median_polish(M)
    sigma = 1.4826 * np.median(np.abs(R), axis=0)
    sigma[sigma < 1e-12] = 1e-12
    Z = R / sigma

    # 4. sensitive heads
    heads, signs, C = pick_heads(Z, man["top_sensitive_heads"])
    print("[+] sensitive heads:", [(int(h // nh), int(h % nh), int(s))
                                   for h, s in zip(heads, signs)])

    # 5. 10-head consensus -> carriers
    A = Z[:, heads] * signs
    avg = A.mean(axis=1)
    order = np.argsort(-np.abs(avg))
    carriers = sorted(int(i) for i in order[:man["carrier_count"]])
    print("[+] |avg z| 24th/25th:", round(float(abs(avg[order[23]])), 2),
          round(float(abs(avg[order[24]])), 2))
    print("[+] carriers:", carriers)

    # 6. carrier channel
    samples = [json.loads(l) for l in
               (PLAY / "samples.jsonl").read_text(encoding="utf-8").splitlines()]
    aliases = sorted(samples[i]["alias"] for i in carriers)
    blobs = {a: carrier_bytes(PLAY / "images" / f"{a}.png") for a in aliases}
    concat = b"".join(blobs[a] for a in aliases)
    assert len(concat) == 8 * man["carrier_count"]

    # 7. proof
    key = hashlib.sha256(concat).digest()
    proof = hmac.new(key, nonce + man["proof_context"].encode(),
                     hashlib.sha256).hexdigest()
    print("[+] instance_key:", key.hex())
    print("[+] proof:", proof)

    # 8. verify
    r = requests.post(BASE + "/api/verify", json={"proof": proof}, timeout=60)
    print("[+] HTTP", r.status_code, r.text)
    print("[+] FLAG:", r.json().get("flag"))


if __name__ == "__main__":
    main()
```

