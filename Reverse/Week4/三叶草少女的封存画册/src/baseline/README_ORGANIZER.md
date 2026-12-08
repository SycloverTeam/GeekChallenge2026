# Pak Encryptor 出题人说明

本版本在保留原 `PakUnpacker_v2` 基线的基础上改成“加密器 + 离线解密”题型。基线完整副本位于
`PakUnpacker_v2_baseline_20260821`，没有被本次修改触碰。

## 题目结构

- 程序入口只接受 `PakUnpacker.exe --encrypt <input> <output>`，输入 64 个十六进制字符后执行带自定义 profile 的 AES-256-ECB/PKCS#7 加密。
- CRT 初始化首先执行独立 debugger tripwire：发现调试器时触发 `DebugBreak` 并终止；随后只暴露环境检查和 callback 注册，DebugPort、异常、时钟检查通过编码后的延迟表在 key callback 中间接执行。
- 环境检查将 PEB.BeingDebugged、PEB.NtGlobalFlag 和进程堆 Flags 合并；同时通过模块、命令行和环境变量扫描 `frida`、`frida-agent`、`frida-gadget`、`frida-server`、`gum-js-loop` 等标记，命中后以非零码退出。没有父进程或 IDA/x64dbg 进程名检测。
- Frida guard 在 CRT 初始化阶段、显示输入提示后、以及 key `memcmp` 前重复执行，防止只绕过启动阶段后再注入。
- `key_callback_core` 仍通过 delegate 的 `+0x48` 间接槽拼接 32 字节 key。真正的 key 分成四个 8 字节全局 part；环境检查直接写 `g_key_part1`，其余三个 part 通过编码目标表间接写入。每个检查函数各自解码一个 part，检测到调试时把动态 fault mask 混入解码，不保存第二份 Bad key。
- AES 保留两处扰动：正常执行使用非零 `round=0x3D`、`schedule=0xA6` profile；KUSER_SHARED_DATA 和 `ProcessDebugFlags` 探针只在调试状态下切换这两个值。
- 不保留解密后门或解密导出；选手必须从加密路径恢复 AES 逆运算并离线解密。

## 文件

- `build/PakUnpacker.exe`：选手程序
- `assets/flag.png.pak`：新 flag 图片的 AES-256-ECB 密文
- `build/PakUnpacker.map`：出题人定位用，不发给选手
- `src/`：反调试、AES、CRT 表、MASM 跳板和密文数据
- `scripts/verify_release.py`：PE、导出和加密/离线解密验收
- `scripts/custom_aes.py`：正常 profile 的离线加/解密实现
- `scripts/solve.py`：恢复 key 后的离线解密示例

## 构建与打包

需要 Visual Studio x64 C++ 工具链和 Python 3：

```powershell
.\build.ps1 -Clean
python .\scripts\verify_release.py
.\package.ps1 -SkipBuild
```

发布包位于 `dist/`。`PakUnpacker_player.zip` 只含 exe 和 pak；
`PakUnpacker_organizer.zip` 含源码、脚本、MAP 和说明。

## 供出题人验收的 key

```text
840696A89596F4442A540069686753219CB1498BD2FC372585853D7428B11EBA
```

该 key 用于生成当前 `assets/flag.png.pak`。无调试器运行时，程序对任意输入文件都应生成可由 `scripts/custom_aes.py` 还原的密文；它不是标准 AES 输出。
