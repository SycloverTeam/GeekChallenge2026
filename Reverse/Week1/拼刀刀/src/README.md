# 拼刀刀 · 就差你这一刀

新生赛 Week 1 逆向题。Windows x86 C 客户端提供本地注册登录、彩色终端菜单、两阶段砍价。每队独立的 Python TCP 服务校验两个邀请码，返回平台注入的 Flag。

启动时先填写平台实例地址，收到成功的 ping 响应后才进入账号菜单。第一阶段需要序号 6 的邀请码，第二阶段需要序号 1000 的邀请码；后续领奖自动使用入口填写的地址。

核心考点：找到邀请码编解码和资格判断，用注册序号 XOR `0x13572468` 构造邀请码。账号使用固定长度记录保存，适合练习修改本地注册计数。

## 目录

- `client/`：界面、规则、固定记录存档、JSON TCP 通信。
- `server/`：服务端、Dockerfile、compose 配置。
- `organizer/solve.py`：独立造码、TCP 领奖和计数修改参考解法。
- `tests/`：两端规则与真实 TCP、终端流程测试。
- `docs/AUTHOR.md`：题面、存档格式和出题人说明。
- `dist/week1/player/`：新版可执行文件和选手说明。
- `dist/week1/`：新版选手附件、服务端包、出题人源码包。

## 构建与验证

```powershell
.\build.ps1
python -m unittest discover -s tests -p "test_*.py" -v
python tests/integration.py
.\package.ps1
python tests/audit_release.py
```

编译器可通过 `build.ps1 -Compiler <gcc.exe 路径>` 指定。保留 `-O0 -fno-inline` 函数边界，发布程序剥离符号。

存档使用 `%LOCALAPPDATA%\KanYiDao\save.dat`，文件格式为 KDD3。旧版 KDD2 存档不兼容，更换客户端前需关闭程序并清理旧存档。源码与旧发布程序已备份在 `backups/before-week1-20261021-104454/`，该备份不进入发布包。

服务监听容器 TCP 8888，继续读取平台动态答案变量 `SYC_FLAG` 并返回 `SYC{变量值}`。新版镜像目标标签为 `linye9999/syc-kandao:2.1`；发布到平台前必须先推送新镜像并替换选手附件。具体部署与兼容边界见 `docs/DEPLOY.md`。项目不包含正式比赛 Flag。
