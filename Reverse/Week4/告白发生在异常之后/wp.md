先读题目“告白发生在异常之后”大概就能猜到是用异常处理藏了控制流。把 `challenge.exe` 拖进 IDA 之后，会发现一个很明显的现象：左下角的自动分析一直在疯狂跑，半天出不来 `finish`，点进校验函数 `sub_1400010C0`（RVA `0x10C0`）一看，里面只能看到三个 `throw`（`PrepareAES`、`EncryptInput`、`CompareCipher`），对应的处理块根本没恢复出来：

![ida-before-undefine](images/ida-before-undefine.png)

这里其实是这题专门设计的一个知识点：**IDA 对 64 位的 C++ 异常（EH4）其实是可以自动分析并直接恢复 `try/catch` 执行流的( 32 位的不行)**。为了不让 IDA 一打开就把 64 位异常直接白给出来，程序在 `ANTICODE` 段塞了一大段约 2MB 的重复垃圾代码，故意把 IDA 的自动分析拖死在那里，让它一直跑不到分析异常元数据那一步。

所以这题主要有两种做法：

1. **预期解法：把垃圾代码 `U` 掉让 IDA 完成异常分析(或者)**

   直接跳到 `ANTICODE` 段那片一直在被反复分析的垃圾代码，选中按 **`U`**（Undefine）取消定义，别让 IDA 继续死磕它。

   等 IDA 跑完自动分析（出现 finish）并完成 64 位 EH4 异常处理识别后，再回去看 `sub_1400010C0` 按 F5，就能直接看到完整的 `try/catch` 状态机和三个处理块：

   ![ida-after-undefine-try-catch](images/ida-after-undefine-try-catch.png)

   - **`PrepareAES`（RVA `0x2610`）**：准备密钥并初始化 BCrypt AES-CBC；
   - **`EncryptInput`（RVA `0x282B`）**：准备 IV 并用 `BCryptEncrypt`（PKCS#7 填充）加密输入；
   - **`CompareCipher`（RVA `0x296D`）**：和 RVA `0x20E390` 处的 32 字节密文 `memcmp`。

   （如果个别 IDA 版本或配置下取消定义并重分析后仍只显示 `throw`，直接用下面的方法 2 顺着异常表跳过去就行。）

2. **手动顺着 EH4 异常表硬找**

   如果不想等 IDA 自动恢复，也可以直接顺着 `.pdata`（`0x211018`）手动把三个 `catch` 扒出来：

   ![ida-exception-table](images/ida-exception-table.png)

   顺着 `stru_14020EAE8` -> `FuncInfo4`（`0x20EB00`）-> `TryBlockMap4` -> `HandlerMap4`，一样能直接拿到上面三个 catch 的入口 RVA（`0x2610`、`0x282B`、`0x296D`），按 `G` 跳过去看就行。

拿到执行流之后，具体逻辑就非常简单了。先看 `PrepareAES` 对应的处理块 `sub_140002610`（RVA `0x2610`）的反编译：

![ida-eh4-prepare-aes](images/ida-eh4-prepare-aes.png)

先拷贝初始密钥 `"geek2026great!!!"`，再调 `sub_140003000(buf, 0)`，然后设置 `AES` 和 `ChainingModeCBC`。`EncryptInput`（`0x282B`）也是一样的套路，拷贝初始 IV `"SycloverGeek2026"`，调 `sub_140003000(buf, 1)`。

至于 RVA `0x1300` 的恒真跳转花指令和 `ANTICODE` 那片垃圾代码都不用管，`sub_140003000` 自己直接用 `call/pop` 跳过整片诱饵，按第二参数 `0` / `1` 分别跳到了 `0x14020DD30` 和 `0x14020DD53`：

![ida-key-iv-xor-masks](images/ida-key-iv-xor-masks.png)

一眼就能看出就是各做两组 64 位 XOR：
- Key 异或后是 **`CxxEHFlow2026!!!`**
- IV 异或后是 **`IDA94UnwindMask!`**

最后拿 RVA `0x20E390` 的 32 字节密文直接 AES-128-CBC 解密即可：

```python
from Crypto.Cipher import AES
from Crypto.Util.Padding import unpad

key_init = b"geek2026great!!!"
key_mask = (0x595E767A2E1D1D24).to_bytes(8, "little") + (0x0000004253554010).to_bytes(8, "little")
key = bytes(a ^ b for a, b in zip(key_init, key_mask))

iv_init = b"SycloverGeek2026"
iv_mask = (0x050B235B55223D1A).to_bytes(8, "little") + (0x1759435326010B2E).to_bytes(8, "little")
iv = bytes(a ^ b for a, b in zip(iv_init, iv_mask))

ct = bytes.fromhex(
    "f4e6e5ca41c849ce564b2d6b78876bd1"
    "66210e892649adcf225ea96268d1f0af"
)

flag = unpad(AES.new(key, AES.MODE_CBC, iv).decrypt(ct), 16).decode("ascii")
print("flag:", flag)
```

运行脚本可以得到 `SYC{unw1nd_th3_h1dd3n_p4th}`。
