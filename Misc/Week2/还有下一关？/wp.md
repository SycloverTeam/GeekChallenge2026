题目叫“还有下一关？”，附件是一个叫 `08_还有下一关.zip` 的压缩包，打开一看里面还是压缩包，典型的套娃 Misc。总共 5 层压缩包，每层考一种不同的 ZIP 解法（最后 flag 也直接点题了：`five_archives_five_ways`）。

**第一关：`08_还有下一关.zip`（注释 Base64）**

拿到压缩包习惯性先看注释，一眼能看到一串 Base64：

```text
cmVjZXB0aW9uLW5vdGUtMjAyNg==
```

直接解码得到密码 **`reception-note-2026`**。用 7-Zip（这层是 WinZip AES 加密）解压出来拿到下一关 `02_ticket.zip`。

**第二关：`02_ticket.zip`（4 字节 CRC32 爆破）**

同样先看注释，提示 `pin=[0-9a-f]{4}`。包里有 `03_legacy.zip`、`pin.txt` 和 `record.mask` 三个文件，其中 `pin.txt` 只有 4 字节，CRC32 是 `0x365EDCE8`。

4 位小写十六进制总共就 65536 种可能，直接写几行 Python 撞 CRC32（或者直接拿掩码爆破压缩包密码）一秒出结果：

```python
import zlib

for i in range(65536):
    s = f"{i:04x}".encode()
    if (zlib.crc32(s) & 0xFFFFFFFF) == 0x365EDCE8:
        print("pin:", s.decode())
```

跑出来密码是 **`9c2e`**。解压得到 `pin.txt`、`record.mask`（内容是 `ARCHIVE-KEY{SYC-*********!!!}`）以及 `03_legacy.zip`。

**第三关：`03_legacy.zip`（ZipCrypto 已知明文攻击）**

看一下 `03_legacy.zip` 的属性：里面 `record.txt`、`words.txt`、`04_vault.zip` 全是 **Store（无压缩）+ 传统 ZipCrypto 加密**。而且 `record.txt` 正好 29 字节，和上一关给的 `record.mask`（`ARCHIVE-KEY{SYC-*********!!!}`）长度完全对得上。

前 16 字节 `ARCHIVE-KEY{SYC-` 和末尾偏移 25 处的 `!!!}` 都是已知明文，直接上 **`bkcrack`** 搞已知明文攻击即可。先把 `ARCHIVE-KEY{SYC-` 存成 `plain.bin`（注意不要带换行），然后跑：

```bash
bkcrack -C 03_legacy.zip -c record.txt -p plain.bin -x 25 2121217d
```

几秒就能跑出内部密钥 `6543e387 908b7bf9 a054c50a`，接着直接导出解密后的压缩包：

![bkcrack-attack](images/bkcrack-attack.jpg)

```bash
bkcrack -C 03_legacy.zip -k 6543e387 908b7bf9 a054c50a -D 03_decrypted.zip
```

解压后拿到 `record.txt`（`ARCHIVE-KEY{SYC-r7M2n4P8x!!!}`）、一个 32 个单词的字典 `words.txt`，以及下一关 `04_vault.zip`。

**第四关：`04_vault.zip`（规则字典爆破）**

看 `04_vault.zip` 的注释，直接给了密码规则 `word-202[4-6][!#]`。拿上一关的 `words.txt`（32 个词）组合一下，总共才 `32 × 3 × 2 = 192` 个密码，写个小脚本用 `pyzipper`（这层也是 WinZip AES 加密）一跑就行：

```python
import pyzipper

words = [w.strip() for w in open("words.txt", encoding="utf-8") if w.strip()]

with pyzipper.AESZipFile("04_vault.zip") as zf:
    for w in words:
        for yr in ("2024", "2025", "2026"):
            for sym in ("!", "#"):
                pwd = f"{w}-{yr}{sym}"
                try:
                    zf.extractall(pwd=pwd.encode())
                    print("password:", pwd)
                    raise SystemExit
                except Exception:
                    pass
```

跑出来密码是 **`Clover-2025#`**，解压拿到最后一关 `05_final.zip`。

**第五关：`05_final.zip`（ZIP 伪加密）**

最后一关没有任何提示，里面只有一个 34 字节的 `flag.txt`。先怀疑是不是 **ZIP 伪加密**，看十六进制能找到文件头（`50 4B 03 04` 后面偏移 `0x06`）和目录区（`50 4B 01 02` 后面偏移 `0x4E`）的全局方式位标记都是 `01 00`：

![pseudo-encryption-hex](images/pseudo-encryption-hex.jpg)

试着把偏移 `0x06` 和 `0x4E` 这两处的 `01 00` 全改成 `00 00` 保存（或者直接脚本改两字节）：

```python
import io, zipfile

data = bytearray(open("05_final.zip", "rb").read())
data[6] = 0
data[78] = 0
with zipfile.ZipFile(io.BytesIO(data)) as zf:
    print(zf.read("flag.txt").decode())
```

改完之后无需密码直接解压成功并通过 CRC 校验，实锤是伪加密，拿到最终 flag：

![flag-extracted](images/flag-extracted.png)

```text
SYC{five_archives_five_ways_2026}
```
