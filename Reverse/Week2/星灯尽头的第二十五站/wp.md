先把附件改名 `fdijkstra` 放到 Linux 里跑一下，从节点 0 出发一步步选出口往节点 25 走，要求找到**最优路线**。但交互时程序只给出口编号不给边权，盲走很容易撞死路（虽然但是还是有人直接几步就试出来了）

所以这题就是要拖进 IDA 把整张带权图还原出来，跑一遍 **Dijkstra** 找最短路。

程序是 strip 过的 ELF64，打开 IDA 顺着 `"epoll dispatch failed"` 这类字符串很快就能看到主分发逻辑：程序初始化建了 26 个 `eventfd` 注册到 `epoll` 里，每次移动往目标节点的 `eventfd` 写个 `1`，然后分发函数里 `epoll_wait` 收到节点编号，查 `.data.rel.ro`（`0x5C80`）里的 26 项函数指针表跳过去执行。

![ida-event-dispatch](images/ida-event-dispatch.png)

普通节点的处理函数里各自带了一组 8 字节的出边数组（在 `.rodata` 的 `0x41F0 ~ 0x4428`，存着 `to` 和编码后的边权），进入节点时会调一个边权解码函数把真实边权算出来：

![ida-decode-weight](images/ida-decode-weight.png)

这里一行就能看清全部运算：根据起终点算出循环右移位数 `(5 * from) ^ (3 * to) ^ 7`，右移完加上 `0x4460` 处表里的 `salt[(from + to) & 0xF]`，再异或 `0x44A0` 处表里的 `key[from]`（两张常量表都在 `.rodata` 中，解出来的合法边权在 `1 ~ 70` 之间）。

走到 25 号终点后顺着 `"The route is too heavy."` 就能定位到终点校验函数：

![ida-finish-node](images/ida-finish-node.png)

先校验一下总权值和边数，过了之后把整条路径按 `"FDG2"`（小端 `0x32474446`）+ 1 字节边数 + 每条边 `(from, to, weight)` + 4 字节小端总权值拼起来，算一次 **SHA-256**，直接和 `.rodata` 里 `0x4430` 处的 26 字节密文逐字节异或就是 flag。

直接写个脚本从二进制里把 26 个处理函数、出边和常量表全抽出来，跑一遍 Dijkstra 再按终点格式异或解密即可：

```python
import struct
import heapq
import hashlib

with open("fdijkstra", "rb") as f:
    data = f.read()

# 1. 从 .rodata 读取两张常量表和 flag 密文
NODE_KEYS = struct.unpack_from("<26I", data, 0x44A0)
SALTS = struct.unpack_from("<16I", data, 0x4460)
FLAG_CT = data[0x4430 : 0x4430 + 26]


def ror32(val: int, shift: int) -> int:
    shift &= 31
    return ((val >> shift) | (val << (32 - shift))) & 0xFFFFFFFF


def decode_weight(u: int, v: int, enc: int) -> int:
    rot = ((u * 5) ^ (v * 3) ^ 7) & 31
    salt = SALTS[(u + v) & 15]
    return ((ror32(enc, rot) + salt) & 0xFFFFFFFF) ^ NODE_KEYS[u]


# 2. 解析 .rela.dyn，拿到 .data.rel.ro (0x5c80) 处 26 个节点处理函数的地址
e_shoff = struct.unpack_from("<Q", data, 40)[0]
e_shentsize, e_shnum, e_shstrndx = struct.unpack_from("<HHH", data, 58)
shstr_off = struct.unpack_from("<Q", data, e_shoff + e_shstrndx * e_shentsize + 24)[0]

handlers = {}
for i in range(e_shnum):
    off = e_shoff + i * e_shentsize
    sh_name, _, _, _, sh_offset, sh_size = struct.unpack_from("<IIQQQQ", data, off)
    name = data[shstr_off + sh_name : data.find(b"\x00", shstr_off + sh_name)].decode()
    if name == ".rela.dyn":
        for r in range(0, sh_size, 24):
            r_offset, _, r_addend = struct.unpack_from("<QQq", data, sh_offset + r)
            if 0x5C80 <= r_offset < 0x5C80 + 26 * 8:
                handlers[(r_offset - 0x5C80) // 8] = r_addend

# 3. 扫描每个处理函数引用的出边数组地址并解码出边
edge_addrs = {}
for u in range(26):
    addr = handlers[u]
    code = data[addr : addr + 256]
    for pos in range(len(code) - 7):
        if code[pos] in (0x48, 0x4C) and code[pos + 1] == 0x8D and (code[pos + 2] & 0xC7) == 0x05:
            disp = struct.unpack_from("<i", code, pos + 3)[0]
            target = addr + pos + 7 + disp
            if 0x41F0 <= target < 0x4430:
                edge_addrs[u] = target
                break

sorted_addrs = sorted(edge_addrs.values()) + [0x4428]
graph = {u: [] for u in range(26)}
for u, start in edge_addrs.items():
    end = sorted_addrs[sorted_addrs.index(start) + 1]
    for off in range(start, end, 8):
        to, enc = struct.unpack_from("<B3xI", data, off)
        if to == 0 and enc == 0:
            break
        w = decode_weight(u, to, enc)
        if 1 <= w <= 70:
            graph[u].append((to, w))

# 4. Dijkstra 求 0 -> 25 最短路径
pq = [(0, 0, [0])]
dist = {}
best_cost, best_path = None, None
while pq:
    cost, u, path = heapq.heappop(pq)
    if u in dist:
        continue
    dist[u] = cost
    if u == 25:
        best_cost, best_path = cost, path
        break
    for v, w in graph[u]:
        if v not in dist:
            heapq.heappush(pq, (cost + w, v, path + [v]))

print("shortest path:", " -> ".join(map(str, best_path)))
print("total cost:", best_cost)

# 5. 按终点格式序列化并 SHA-256 异或解密 flag
buf = bytearray(b"FDG2")
buf.append(len(best_path) - 1)
for u, v in zip(best_path, best_path[1:]):
    w = next(w for to, w in graph[u] if to == v)
    buf += struct.pack("<BBH", u, v, w)
buf += struct.pack("<I", best_cost)

digest = hashlib.sha256(buf).digest()
flag = bytes(c ^ d for c, d in zip(FLAG_CT, digest)).decode()
print("flag:", flag)
```

运行脚本可以得到最短路线 `0 -> 13 -> 20 -> 17 -> 6 -> 9 -> 2 -> 8 -> 4 -> 25`（总权值 `222`），flag 为 `SYC{3fd_5h0r7357_p47h_k3y}`。直接把路线里的节点编号逐行喂给原程序也能直接吐出 flag。
