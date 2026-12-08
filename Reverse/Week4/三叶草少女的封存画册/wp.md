先看附件给了 `PakUnpacker.exe` 和 `flag.png.pak`，跑一下发现程序只带 `--encrypt` 加密功能，没有解密。所以这题的思路很直接：把里面的 key 和加密逻辑逆出来，自己写个脚本把 `flag.png.pak` 解密还原成图片即可。

把程序拖进 IDA，从 `main` 往里看，在调 `PakUnpacker_KeyReady` 之前，程序从一个全局对象偏移 `0x48` 处取出一个回调函数指针直接调用，用来生成 32 字节的 key。

对这个全局对象按 `X` 查交叉引用，就能摸到给它赋回调指针的初始化函数；再对这个初始化函数往上追一层交叉引用，就能直接定位到 **`.CRT$XCU` 节**（CRT 全局初始化表，程序在进 `main` 之前就会按顺序先跑一遍）。

在 `.CRT$XCU` 里可以看到 3 个入口：
- 第一个是单纯的调试器拦截（查 `IsDebuggerPresent`、`CheckRemoteDebuggerPresent`、PEB 和 `DebugPort`，命中直接断下退出）；
- 第二个进到环境检查（查 PEB、`NtGlobalFlag`、进程堆标志，顺带扫了一圈模块和环境变量防 Frida），正常分支解出**第一段** 8 字节 key；
- 第三个就是刚才追到的回调注册函数：它除了把真正拼 key 的回调函数挂到全局对象上，还把另外 3 个检测函数的地址做异或编码塞进了一张延迟表，同时把 4 段 key 的写入地址也异或编码存了起来。

![ida-register-key-callback](images/ida-register-key-callback.png)

等 `main` 真正调到那个回调时，它会先把延迟表里的 3 个函数依次解码跑一遍，再把四段 8 字节拼成 32 字节 key（或者更省事一点：只要顺着任意一段找到那个公共的 8 字节解码函数，直接对它按 `X` 查交叉引用，就能把全部 4 处反调试和对应的 4 组编码数据一网打尽）：

1. **第一段（`.CRT$XCU` 环境检查）**：PEB、堆标志 + 反 Frida。
2. **第二段（延迟表第 1 项）**：调 `NtQueryInformationProcess` 查 `ProcessDebugPort`（信息类 `7`），同时调 `InspectQueryEntry` 检查查询例程入口，把检测结果传给解码函数。

![ida-key-stage](images/ida-key-stage.png)

3. **第三段（延迟表第 2 项）**：注册 VEH 触发断点异常的 VEH / SEH 异常探针。
4. **第四段（延迟表第 3 项）**：`RDTSC` 计时探针加花指令。

这里反调试原理不多解释，直接按正常分支把四段解码逻辑静态逆出来（或者过掉反调试在 `PakUnpacker_KeyReady` 处直接 dump），拼出来的 32 字节 key 是：

```text
840696A89596F4442A540069686753219CB1498BD2FC372585853D7428B11EBA
```

拿到 key 之后直接套标准 AES-256-ECB 去解会发现解出来的不是 PNG，说明算法动过手脚。回去看加密函数，S 盒、ShiftRows、MixColumns 全是标准的，唯独密钥扩展和轮密钥加各多传了一个字节，往上追来源就到了 `sub_140002A80`：

![ida-aes-tweaks](images/ida-aes-tweaks.png)

这里一眼能看出埋了个暗桩：读 `0x7FFE02D4`（用户态共享页的调试标志）和查 `ProcessDebugFlags`（`0x1F`）。正常跑的时候拿到的是 **`0xA6`** 和 **`0x3D`**，一旦被调试就会切成 `0xF1` 和 `0xAC`。具体改动就两处：
- 密钥扩展里每 32 字节异或 Rcon 的时候多异或一个 `0xA6`；
- 轮密钥加里每个字节多异或一个 `0x3D`。

剩下的直接按正常分支的参数写个离线 AES-256-ECB 解密脚本，去一下 PKCS#7 padding 即可：

```python
SBOX = bytes.fromhex(
    "637c777bf26b6fc53001672bfed7ab76ca82c97dfa5947f0add4a2af9ca472c0"
    "b7fd9326363ff7cc34a5e5f171d8311504c723c31896059a071280e2eb27b275"
    "09832c1a1b6e5aa0523bd6b329e32f8453d100ed20fcb15b6acbbe394a4c58cf"
    "d0efaafb434d338545f9027f503c9fa851a3408f929d38f5bcb6da2110fff3d2"
    "cd0c13ec5f974417c4a77e3d645d197360814fdc222a908846eeb814de5e0bdb"
    "e0323a0a4906245cc2d3ac629195e479e7c8376d8dd54ea96c56f4ea657aae08"
    "ba78252e1ca6b4c6e8dd741f4bbd8b8a703eb5664803f60e613557b986c11d9e"
    "e1f8981169d98e949b1e87e9ce5528df8ca1890dbfe6426841992d0fb054bb16"
)
INV_SBOX = bytes(SBOX.index(i) for i in range(256))
RCON = [0x01, 0x02, 0x04, 0x08, 0x10, 0x20, 0x40, 0x80, 0x1B, 0x36, 0x6C, 0xD8, 0xAB, 0x4D]


def gmul(a: int, b: int) -> int:
    p = 0
    for _ in range(8):
        if b & 1:
            p ^= a
        hi = a & 0x80
        a = (a << 1) & 0xFF
        if hi:
            a ^= 0x1B
        b >>= 1
    return p


MUL = {b: bytes(gmul(a, b) for a in range(256)) for b in (9, 0xB, 0xD, 0xE)}


def expand_key(key: bytes, schedule_tweak: int = 0xA6) -> bytes:
    w = bytearray(key)
    rcon_idx = 0
    while len(w) < 240:
        t = list(w[-4:])
        if len(w) % 32 == 0:
            t = [SBOX[t[1]], SBOX[t[2]], SBOX[t[3]], SBOX[t[0]]]
            t[0] ^= RCON[rcon_idx] ^ schedule_tweak
            rcon_idx += 1
        elif len(w) % 32 == 16:
            t = [SBOX[b] for b in t]
        for b in t:
            w.append(w[-32] ^ b)
    return bytes(w)


def inv_shift_rows(b: list[int]) -> list[int]:
    b[1], b[5], b[9], b[13] = b[13], b[1], b[5], b[9]
    b[2], b[6], b[10], b[14] = b[10], b[14], b[2], b[6]
    b[3], b[7], b[11], b[15] = b[7], b[11], b[15], b[3]
    return b


def inv_mix_columns(b: list[int]) -> list[int]:
    out = [0] * 16
    t9, tb, td, te = MUL[9], MUL[0xB], MUL[0xD], MUL[0xE]
    for c in range(4):
        i = c * 4
        a0, a1, a2, a3 = b[i : i + 4]
        out[i] = te[a0] ^ tb[a1] ^ td[a2] ^ t9[a3]
        out[i + 1] = t9[a0] ^ te[a1] ^ tb[a2] ^ td[a3]
        out[i + 2] = td[a0] ^ t9[a1] ^ te[a2] ^ tb[a3]
        out[i + 3] = tb[a0] ^ td[a1] ^ t9[a2] ^ te[a3]
    return out


def decrypt_block(block: bytes, rk: bytes, round_tweak: int = 0x3D) -> bytes:
    state = [block[i] ^ rk[14 * 16 + i] ^ round_tweak for i in range(16)]
    for rnd in range(13, 0, -1):
        state = inv_shift_rows(state)
        state = [INV_SBOX[x] for x in state]
        state = [state[i] ^ rk[rnd * 16 + i] ^ round_tweak for i in range(16)]
        state = inv_mix_columns(state)
    state = inv_shift_rows(state)
    state = [INV_SBOX[x] for x in state]
    state = [state[i] ^ rk[i] ^ round_tweak for i in range(16)]
    return bytes(state)


key = bytes.fromhex("840696A89596F4442A540069686753219CB1498BD2FC372585853D7428B11EBA")
rk = expand_key(key)

with open("flag.png.pak", "rb") as f:
    cipher = f.read()

plain = bytearray()
for i in range(0, len(cipher), 16):
    plain.extend(decrypt_block(cipher[i : i + 16], rk))

pad = plain[-1]
plain = bytes(plain[:-pad])
assert plain[:8] == b"\x89PNG\r\n\x1a\n"

with open("flag.png", "wb") as f:
    f.write(plain)
```

运行脚本解出 `flag.png`，打开看画板就是 flag：`SYC{R4k_UNP4CK3R_m4sT3r}`。

![recovered-album](images/recovered-album.png)
