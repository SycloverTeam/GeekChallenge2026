# Pak Encryptor 官方解题思路

## 1. 从主流程建立目标

`main` 只做参数检查、读入 key、调用 delegate、读取输入文件并调用 AES 加密。它不会解密 `flag.png.pak`，也没有保留解密导出，因此应把程序当成已知明文的加密 oracle，并准备离线实现。

## 2. 追 delegate 和 key 材料

`KeyDelegate::Execute` 从对象偏移 `0x48` 取函数指针。回溯到 `key_callback_core`，可以看到四个 8 字节 part 被间接取出并拼接成 32 字节 key。

材料的写入端不在 `main` 的普通调用图里，而在 CRT 初始化、各自的反调试函数和 key callback 的编码延迟表后面。设计上只有环境函数直接引用 `g_key_part1`；其余 part 通过编码目标表间接写入：

1. CRT tripwire：`IsDebuggerPresent`、远程调试器、PEB 和 DebugPort，命中后触发断点。
2. 环境检查：`GS:[0x60]` 的 PEB 字段和进程堆 Flags；并扫描模块、命令行和环境变量排除 Frida，解码 part1。
3. `NtQueryInformationProcess` 信息类 7（DebugPort），通过间接目标解码 part2。
4. VEH/SEH 异常探针解码 part3。
5. `RDTSC` 时钟探针和花指令路径解码 part4。

让检查走干净分支，或分别逆向四个解码循环，可得到：

```text
840696A89596F4442A540069686753219CB1498BD2FC372585853D7428B11EBA
```

## 3. 定位 AES 微改

AES 的轮函数保留 AES-256 结构，但 `expand_key` 和 `add_round_key` 各多了一个字节参数。向上追该参数，会到 `runtime_cipher_mix`：它读取用户态共享页的调试状态，并查询 `ProcessDebugFlags`（信息类 31）。正常运行使用非零的 `0x3D/0xA6` profile；调试状态会切换其中的值，导致结果与正常 profile 不同。

因此离线实现必须保留两个正常扰动，而不是直接调用标准 AES。组织方工具 `scripts/custom_aes.py` 给出了同构实现。

## 4. 离线逆运算

程序不提供解密后门。根据 `encrypt_block`、逆 S 盒、逆 ShiftRows 和逆 MixColumns 自行实现带两个 tweak 的 AES-256-ECB 解密，去除 PKCS#7 padding 后即可得到 PNG 和最终 flag。

示例：

```powershell
python .\scripts\solve.py .\assets\flag.png.pak .\offline_flag.png
```
