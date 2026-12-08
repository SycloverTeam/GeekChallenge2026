# FaultLine 出题设计

## 题目目标

题目训练三件事：

1. 识别 UPX 并定位真实 OEP；
2. 区分“离线重建后的文件”和“运行时解压后的内存映像”；
3. 从外层 loader 中恢复、解密并分析第二个 PE。

题目不是通过破坏 UPX 压缩流制造随机错误。UPX 的压缩/解压仍然是无损的，
差异来自魔改 runtime stub 在 OEP 前执行的一次确定性修复。官方工具能正常识别、
测试和脱壳，但离线脱壳不会执行目标文件中的 stub。出题与验题工具都固定为
UPX 5.2.1，避免格式版本差异掩盖预期现象。

## 三层结构

### 第一阶段密钥门禁

loader 的命令行接口为 `challenge.exe <4 位十六进制 key> <flag>`。key 会参与
xorshift32 初始状态，而不是单独做一个明文比较。解密结果只有在 key 正确时才会
同时满足 `MZ`、`PE\0\0`、PE32 以及 `plain_crc32`。因此做题人可以先修复 vault，
再枚举 `0x0000..0xffff`，用 PE 头作为低成本 oracle；当前构建的 key 是 `0721`。
错误 key 与损坏 payload 都统一返回 `validation failed`（退出码 2），不会通过输出
字符串暴露失败发生在完整性检查还是密钥解密阶段。

### 第一层：魔改 UPX runtime stub

发布文件由项目内的魔改 UPX 5.2.1 打包。它保留标准 UPX 压缩流和元数据，
在 x86 runtime loader 内加入中性的 `PEAUX01` 内部片段。这个名称只存在于出题人
packer 的 linker 数据中，最终 PE section table 仍只有 `UPX0/UPX1/UPX2`。

片段被放在 `PEDOJUMP` 前，先从 `FS:[0x30]` 的 PEB 读取 image base，再遍历整个
密文区执行可逆恢复。它保存并恢复通用寄存器与 EFLAGS，执行完立即进入原 OEP 跳转。
没有可见 payload marker，也不依赖该阶段已经被修改的 `ESI` 值。

官方 `upx -d` 会重建正确的 loader 和原始 section table，例如
`.text/.data/.rdata`，但它不会运行目标文件中的 runtime 片段，所以重建文件中的 payload 仍是
加壳前故意放入的错误密文。这正是“正确 loader + 错误 payload”。官方 UPX
不会验证目标 stub 是否与官方模板行为完全相同，它按标准元数据解析压缩内容。

`upx -t` 只验证 UPX 压缩数据及容器完整性，不执行内层 loader，也不验证 payload
语义，因此对题目报告 `[OK]` 是预期行为。

### 第二层：外层 loader

loader 内嵌一个没有可见 magic 的 24 字节 payload header。header 包含：

- 被流加密的 `stage.dll`；
- 明文长度、nonce 和明文 CRC32；
- 三个不参与修复的混淆字段；
- 被逐字节变换的整个加密密文区。

runtime 使用滚动 32 位状态生成非零字节 mask，对整个密文区执行 XOR；同一 XOR
循环在运行时逆向恢复密文，未恢复数据的 `MZ`、PE 签名和后续内容都会失效。

loader 源码中已经完全删除修复代码、修复参数解码和 UPX section 判断。它只负责
使用 stage key 解密、校验明文 CRC、手动映射 DLL。官方 `upx -d` 不执行目标文件中的
runtime stub，因此离线输出保留错误密文。由于 packer 不再用于重复构建，固定 RVA
是有意设计，不属于通用功能。

构建时设置 `FAULTLINE_UPX` 只负责选择自定义 packer，不再通过宏切换 loader 行为。
无论哪种构建，loader 中都不存在 fallback；正式发布文件只能依靠 runtime stub 修复。

GitHub ZIP 缺少的 vendor 内容已经从官方源码包补齐到
`build/upx-5.2.1-stock-src`。当前环境已实际构建并验证两个 5.2.1 工具：

- `build/faultline-upx.exe`：含中性 pre-OEP 修复片段，仅用于生成题目；
- `build/upx-5.2.1-stock.exe`：未修改，用于验证官方 `-d` 和 `-t`。

常规环境可使用 `scripts/build_custom_upx.ps1` 的 CMake 流程。当前机器因旧 MinGW
与 Ninja 子进程问题，使用 `scripts/build_custom_upx_manual.ps1`，由 LLVM 顺序编译。
系统默认 `upx` 已更新为未修改的源码构建版 5.2.1，魔改版没有安装到 PATH。

因此：

- 正常运行打包文件：修复成功，得到正确内层 PE；
- 对文件执行 `upx -d` 后运行：不执行修复，只报 `validation failed`；
- 在 UPX stub 跳转 OEP 前做内存 dump：可得到已经修复的 payload；
- 逆向 loader：可以离线复现修复和解密。

### 第三层：内层 checker

解密结果是 PE32 DLL。loader 不落地 DLL，而是完成以下手动映射步骤：

- 分配 `SizeOfImage`；
- 复制 PE headers 和 sections；
- 应用 `HIGHLOW` relocation；
- 解析 import table；
- 设置 section 内存权限；
- 调用 DLL entry point；
- 定位并调用导出函数 `check_flag`。

checker 将 28 字节输入按 PKCS#7 补齐为 32 字节，使用固定 DES-ECB 密钥
`GEEK2026` 加密，再与 32 字节常量表比较。

## 预期解法

### 动态路线

1. 在 UPX 的 `jmp original_entry` 附近下断点；
2. 对比修复片段执行前后的 loader 内存，确认整个密文区发生变化；
3. 在跳转 OEP 前 dump 已修复的外层映像或直接提取 payload 内存区；
4. 枚举首层 key，并在解密完成处 dump `MZ` 开头的连续 DLL 文件缓冲区；
5. 分析 `check_flag`。

### 静态路线

1. `upx -d challenge.exe` 得到可分析的 loader；
2. 逆向 packed 文件的 pre-OEP runtime 片段，恢复全量 XOR 循环；
3. 按照密文长度复现整段 payload 恢复；
4. 枚举 16 位 key，复现 xorshift32 字节流和位置掩码，用 PE 头筛选；
5. 用 CRC32 验证完整恢复结果；
6. 逆向 `stage.dll` 的 `check_flag`。

`author/solve.py` 是用于回归验证的静态复现脚本。预期比赛路线仍以 OEP 前动态对比和
内存 dump 为主；静态复现始终在理论上可行，但不再能从 loader fallback 或错误字符串
直接获得修复参数。

## 难度调节

当前版本建议定为中等难度。需要加难时，优先采用以下方式：

- 将固定 payload RVA 改成由多个 PE header 字段组合计算；
- 把修复偏移拆成两处计算，并延迟到不同函数；
- 进一步拆分固定地址计算，或把 payload 放到不易识别的 section；
- 将内层 checker 换成 10 到 20 条指令的小型 VM；
- 加入两个能通过 PE 头检查但 CRC 错误的 decoy vault。

不建议依赖反调试、睡眠、环境指纹或故意损坏 PE header。这些机制通常只增加不稳定性，不增加核心逆向价值。

## 发布清单

对选手只发布：

- `dist/challenge.exe`

不要发布：

- `author/`
- `scripts/verify.ps1`
- `dist/stage.dll`
- `dist/manifest.json`
- `dist/challenge-unpacked-decoy.exe`

题目描述可以写成：

> 线路已经恢复，但离线记录和现场状态并不一致。找出校验器真正接受的输入。

不建议在题面中直接说明内层是 DLL、存在多点修复或使用 CRC32。
