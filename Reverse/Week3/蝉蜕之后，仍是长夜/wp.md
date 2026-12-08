先用 DIE 查一下壳，一眼看出是 UPX。

![die-upx-detection](images/die-upx-detection.png)

直接 `upx -d` 能正常脱壳不报错，但拿脱出来的程序去跑或者拿里面的密文去爆破，会发现怎么都过不了。题目本身也在暗示“外衣脱下以后看到的未必是真的”，所以直接上 x32dbg 手动脱壳，下硬件断点停在真正的 OEP `0x4012E0`。

![x32dbg-oep](images/x32dbg-oep.png)

把内存里停在 OEP 的程序 dump 出来，和直接 `upx -d` 脱壳的文件丢进 IDA 左右对比一下，一眼就能看出 `byte_405038` 这块 12288 字节的数据完全不一样：

![ida-runtime-payload-comparison](images/ida-runtime-payload-comparison.png)

往回看壳在跳回 OEP 之前（`0x4112A7 ~ 0x4112DC`），藏了一段运行时修复逻辑：从 `image_base + 0x5020` 读出长度 `0x3000`，拿初始状态 `0xC17F3A29` 对 `0x5038` 处的密文逐字节跑了个 LCG 异或：

```python
state = (state * 0x3D + 0xA7) & 0xFFFFFFFF
ciphertext[i] ^= (state & 0xFF) | 1
```

官方 `upx -d` 只是离线解压不会跑这段 stub，所以要么从 OEP 直接 dump，要么自己把这几行修复补一遍。

修复完数据之后看外层 loader，逻辑也不复杂：从 `0x5020` 读出长度、`nonce` 和预期 CRC32（`0x365EB72E`），把输入的 4 位十六进制通行码混进去跑 `xorshift32` 解密这 12288 字节，校验完 CRC32 就直接在内存里加载成一个 DLL 并调用导出函数 `check_flag`。

通行码只有 16 位（`0 ~ 65535`），直接爆破就行。注意光靠 `MZ` 头会撞出 `0721` 和 `7e01` 两个，加上 `PE\0\0` 和 CRC32 校验，唯一解是 **`0721`**。

把解出来的内层 DLL 拖进 IDA 看导出函数 `check_flag`（RVA `0x12D0`）：

![ida-stage-dll-check-flag](images/ida-stage-dll-check-flag.png)

这里一眼看出是标准 **DES-ECB**：要求输入 28 字节，末尾补 4 个 `0x04`（PKCS#7），密钥直接就是 RVA `0x40A0` 处的 **`GEEK2026`**，加密完和 RVA `0x4080` 的 32 字节密文比对。

直接先 `upx -d challenge.exe -o unpacked.exe`，然后跑下面脚本一步把补修、爆破通行码、提 DLL 和 DES 解密全干完：

```python
import struct
import zlib
import pefile
from Crypto.Cipher import DES

# 1. 补齐魔改 UPX stub 的运行时修复
pe = pefile.PE("unpacked.exe")
raw = bytes(pe.__data__)

size, nonce, expected_crc = struct.unpack_from("<III", raw, pe.get_offset_from_rva(0x5020))
cipher_off = pe.get_offset_from_rva(0x5038)
repaired = bytearray(raw[cipher_off : cipher_off + size])

state = 0xC17F3A29
for i in range(size):
    state = (state * 0x3D + 0xA7) & 0xFFFFFFFF
    repaired[i] ^= (state & 0xFF) | 1

# 2. 外层 loader 的 xorshift32 解密
MIX = ((0x6D5A56DA ^ 0xA5C31F27) + (0x10293847 ^ 0x5F16C7B9)) & 0xFFFFFFFF


def decrypt_stage(data: bytes, key: int, length: int | None = None) -> bytes:
    n = len(data) if length is None else length
    s = (MIX ^ nonce ^ ((key * 0x045D9F3B) & 0xFFFFFFFF) ^ ((key << 16) | key)) & 0xFFFFFFFF
    s = ((s << 7) | (s >> 25)) & 0xFFFFFFFF
    out = bytearray(n)
    for i in range(n):
        if i % 4 == 0:
            s ^= (s << 13) & 0xFFFFFFFF
            s ^= s >> 17
            s ^= (s << 5) & 0xFFFFFFFF
        out[i] = data[i] ^ ((s >> (8 * (i % 4))) & 0xFF) ^ ((i * 0x3D + 0x17) & 0xFF)
    return bytes(out)


# 3. 爆破 16 位通行码，提取内层 DLL
stage_dll = None
stage_key = None
for key in range(65536):
    if decrypt_stage(repaired, key, 2) != b"MZ":
        continue
    cand = decrypt_stage(repaired, key)
    if (zlib.crc32(cand) & 0xFFFFFFFF) != expected_crc:
        continue
    nt_off = struct.unpack_from("<I", cand, 0x3C)[0]
    if cand[nt_off : nt_off + 4] == b"PE\0\0":
        stage_key, stage_dll = key, cand
        break

print(f"passcode: {stage_key:04x}")

# 4. 读取 DES 密钥和目标密文直接解密
dll_pe = pefile.PE(data=stage_dll)
des_key = dll_pe.get_data(0x40A0, 8)
target_ct = dll_pe.get_data(0x4080, 32)

plain = DES.new(des_key, DES.MODE_ECB).decrypt(target_ct)
print("flag:", plain[: -plain[-1]].decode("ascii"))
```

运行脚本可以得到通行码 `0721` 和最终 flag：`SYC{UPX_St4g3_F4ult_L1n3_32}`。
