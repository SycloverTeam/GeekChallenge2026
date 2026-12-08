# 服务端部署

Week 1 精简版使用镜像标签 `linye9999/syc-kandao:2.1`。构建上下文为 `server/`，监听 `0.0.0.0:8888`（TCP）。每队独立容器，由平台映射外部端口。

```sh
docker build -t linye9999/syc-kandao:2.1 ./server
docker run --rm -p 8888:8888 -e 'SYC_FLAG=LOCAL_TEST_ONLY' linye9999/syc-kandao:2.1
```

标签在本地构建后仍需单独推送，平台才能拉取：

```sh
docker push linye9999/syc-kandao:2.1
```

## 平台配置

- 镜像：推送完成后填写 `linye9999/syc-kandao:2.1`。
- TCP 端口：8888；HTTP 端口留空。
- 动态答案变量名：`SYC_FLAG`；Flag 包裹：`SYC`。
- 自定义环境变量关闭，动态附件关闭。
- 附件使用 `dist/week1/拼刀刀_选手附件.zip`。

新版邀请码为 `KD-` 加 8 位十六进制，与旧版不兼容。镜像和附件必须一起更新；旧实例不会自动更新，需重新开启实例。不要覆盖旧 1.0 标签。

客户端启动入口会发送 ping。服务端需要支持 `{"op":"ping"}` 并返回 `{"ok":true}`，因此需使用匹配的 2.1 镜像。连接验证后，后续菜单只提供活动操作。

## Flag 与运行限制

服务端直接读取平台注入的 `SYC_FLAG`，返回 `SYC{变量值}`。变量已经带有完整 `SYC{...}` 时返回原值。平台注入 UUID 时答案仍是 `SYC{UUID}`，容器不会改变环境变量或自行随机生成 Flag。

本地可通过 `FLAG` 传入完整测试 Flag，优先级高于 `SYC_FLAG`。正式环境不要额外设置 `FLAG`，以免覆盖平台答案。其他平台可设置 `FLAG_ENV_NAME`、`FLAG_WRAP`。最终结果必须为 1～512 个可打印 ASCII 字符，缺失或非法则拒绝启动。

服务端无数据库、无持久化目录，使用 UID/GID 65534，可运行在只读根文件系统中。并发上限 64，请求上限 4096 字节，读超时 5 秒。Dockerfile 和 compose 安全配置保留。

## 验收

连通性：`nc HOST PORT` 后输入 `{}` 回车，得到 `{"ok":false,"error":"BAD_REQUEST"}`。

活动入口测试：输入 `{"op":"ping"}` 回车，得到 `{"ok":true}`，该请求不返回 Flag。

出题人测试：`python organizer/solve.py redeem HOST PORT`。也可运行新版客户端完成完整流程。服务端返回的平台 Flag 应可直接提交；平台验收必须使用新实例，验证注入、端口转发、判题及销毁。

不要把服务端部署包、源码包、参考解法或本地测试存档放进选手附件。
