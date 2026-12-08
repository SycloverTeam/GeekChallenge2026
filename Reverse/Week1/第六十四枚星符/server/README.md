# 第六十四枚星符：部署归档

监听 TCP 12345。原始 `../src/test.py` 是固定 flag 的 Python 参考服务，会 UTF-8 解码后重新编码输入；
本目录是工作区已有的平台部署实现，支持 `SYC_FLAG`/`FLAG` 动态注入，C 实现保留原始输入字节。
静态版入口在没有注入值且允许生成时自动生成 token；应优先传入平台 token。
这里未确认实际比赛实例最终采用哪一种实现，保留两者以供核对。

Python 版：在本目录执行 `docker build -t geek2026-base64 .`。
Linux x86-64 静态版（需要 gcc 与静态 C 运行库）：

```sh
gcc -O2 -static -pthread -o server_static server_static.c
gcc -O2 -static -o launcher_static launcher_static.c
docker build -f Dockerfile.scratch -t geek2026-base64-static .
docker run --rm -p 127.0.0.1:12345:12345 -e SYC_FLAG=local_test_only geek2026-base64-static
```

本地测试答案为 `SYC{local_test_only}`。服务无选手附件；源码、题解用于赛后公开归档。
本次整理没有启动容器，也没有连接比赛服务。上层 WP 中的空白 PORT 是待填写模板。
