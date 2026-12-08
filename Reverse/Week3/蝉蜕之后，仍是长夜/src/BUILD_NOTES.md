# 构建依赖与版本

源码工程为 FaultLine（目录原名 upx_d）；现有 dist/challenge.exe 与正式附件中的 EXE 哈希相同。
这里收录 loader、stage、已生成 payload、生成脚本、作者解法和自定义 UPX runtime 补丁。
构建需要 Windows、32 位 MinGW GCC/G++、Python 3、官方 UPX 5.2.1，以及带完整 vendor 子模块的 UPX 5.2.1 源码。
UPX 上游：https://github.com/upx/upx 。第三方源码及工具链从上游获取，遵守其各自许可证。
本包未复制整个 UPX 工具链或构建缓存；项目自有修改在 scripts/patch_upx_runtime.py。

按 README.md 的 Build 步骤构建。务必显式传入 `-Source` 指定上游源码目录；
manual 构建脚本中的 LLVM、MinGW 路径需要按本机调整。
补丁固定了当前题目布局的 RVA；更换编译器或参数导致布局改变时，需要重新核对这些常量。
本次仅核对现有发布产物和工程来源，没有重新构建或重新运行题目。
