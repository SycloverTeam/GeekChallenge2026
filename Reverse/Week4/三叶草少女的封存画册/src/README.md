# 画册题源码与最终附件的对应关系

`baseline/` 来自 2026-09-24 修改输入方式之前的出题人源码备份，保留手动输入 key 的版本。
`PakUnpacker_player/` 是最终补丁使用的原始二进制及密文输入。
`comparison/` 是最终附加校验的 C++ 源码、当时编译的辅助 DLL、PE 补丁脚本及哈希记录。
辅助 DLL 是复现补丁的构建输入，不是程序运行依赖。

原始 EXE SHA-256：`7f68e39ddc7d9edb82741c30630a0b5a0f6696956cb76d86a1d5877709fd0ac0`。
最终 EXE SHA-256：`8ba79494d623a590d0c6aaa939448eb67915b65fd035a6bc518791eb75ef3860`。

安装 `pefile` 后，执行 `python comparison/patch_attachment.py`，结果在 `comparison/modified/`。
脚本对输入基线有固定哈希断言，不能直接对任意重编译的 EXE 应用固定 RVA 补丁。
本次在独立验证目录复现补丁并核对最终哈希；没有宣称从 C++ 全量构建可逐字节复现原始 EXE。

重编译 helper：在 MSVC x64 Native Tools 命令行进入 `comparison/`，运行：

```bat
cl /nologo /c /O2 /Ob1 /Oi /GS- /GR- /W4 /std:c++20 entry_check.cpp
link /nologo /DLL /NOENTRY /NODEFAULTLIB /FIXED /DYNAMICBASE:NO /BASE:0x180000000 /OUT:entry_check.dll entry_check.obj
```

重新生成图片可能覆盖现存图片。归档 assets 保留备份内实际图片；以题根目录的正式 ZIP 为准。
