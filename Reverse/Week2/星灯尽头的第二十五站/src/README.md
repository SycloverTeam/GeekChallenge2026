# fdijkstra

`eventfd + epoll` 驱动的带权图 CTF 逆向题终端版。

## 构建

在 Linux 或 WSL 中运行：

```bash
make release
make test
make package
```

调试构建：

```bash
make debug
make asan
```

发布文件位于 `dist/`。生成器、私有图和作者 solver 不应随比赛附件发布。

## 设计

- 节点 0 为起点，节点 25 为终点。
- 每个节点对应一个 `eventfd`，由 `epoll_wait` 调度。
- eventfd 只携带固定通知值 `1`，真实边权在目标 handler 中解码。
- handler 只提供节点编号和编码出边。
- 生成器保证贪心路线到达终点但成本更高，并至少设置3处诱导边。
- 终点先验证混淆后的累计距离，再验证路径摘要。
- 正确最短路径序列化后计算 SHA-256，与不超过32字节的 Flag XOR。
- VM 核心通过 `vm_start/vm_select` 与终端 UI 分离。

比赛附件只取 `package/`；`dist/` 允许保留本地 IDA 数据库等分析文件。
