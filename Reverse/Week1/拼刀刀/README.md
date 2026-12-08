# 拼刀刀 · 就差你这一刀

- 出题人：绫夜
- 方向：Reverse
- 周次：Week1
- 附件：[pdd.zip](pdd.zip)
- 服务端：[server/](server/)（部署说明见 [docs/DEPLOY.md](docs/DEPLOY.md)）
- 源码：[src/](src/)
- 题解：[wp.md](wp.md)

客户端：`pdd.zip`，内含 Windows x86 程序 `pdd/KanYiDao.exe`。
请使用平台提供的 TCP 地址和端口。启动后连接实例，完成活动并领取 Flag。
服务端监听 TCP 8888；本地部署参考 `docs/DEPLOY.md`，在 server/ 下设置 SYC_FLAG 后运行 Docker Compose。

## 归档文件

- `pdd.zip`：原样保留 final/7 正式附件。
- `src/`：Week 1 出题人源码包（客户端、服务端、构建脚本、作者解法、测试）。
- `server/`、`docs/DEPLOY.md`：从 final/7 的原始服务端 ZIP 解出。
- `wp.md`、`images/`：现有官方题解及其引用图片。

已核对服务端逐字节匹配 Week 1 源码包。该源码包未携带与 final/7 相同哈希的客户端构建产物；
本次未重新编译客户端，因此只确认源码版本和协议对应关系，不保证逐字节重建客户端。
旧源码文档中的镜像标签是历史记录，实际使用时应自行构建；本次没有访问或推送镜像。
