# 星灯尽头的第二十五站

- 出题人：绫夜
- 方向：Reverse
- 周次：Week2
- 附件：[challenge](challenge)
- 源码：[src/](src/)
- 题解：[wp.md](wp.md)

末班车驶过以后，城里的路灯开始一盏接一盏地醒来。

她在第二十五站等你，手里攥着一张还没寄出的车票。

「能到这里的路有很多。可是，我想见到那个没有背负太多遗憾的你。」

循着亮起的灯往前走吧。
能抵达终点的，未必就是那条最轻的路。

附件：`challenge`，为 Linux x86-64 ELF 可执行文件，请勿用文本编辑器修改它。

建议使用 Ubuntu 22.04 或更新的 Linux 环境（需提供 `GLIBC_2.34` 符号版本）。将附件放到 Linux 中，例如：

```bash
cp challenge fdijkstra
chmod +x fdijkstra
./fdijkstra
```

从节点 0 出发，按提示逐行输入下一站的节点编号。找到通往节点 25 的最轻路线，提交程序给出的完整 flag。

Flag 格式：`SYC{...}`。


## 归档文件

本目录保留原题附件，`wp.md` 为现有官方题解；`src/` 为出题源码及配套材料。
