# 三叶草少女的封存画册

- 出题人：绫夜
- 方向：Reverse
- 周次：Week4
- 附件：[PakUnpacker_player.zip](PakUnpacker_player.zip)
- 源码：[src/](src/)
- 题解：[wp.md](wp.md)

社团招新那天，她把一张照片藏进了旧资源包。

银发、橙色外套，还有风里轻轻摇晃的四叶草——本该如此清晰的夏日，如今只剩下一串读不懂的字节。

「这个工具只会把回忆封起来。至于怎么打开……就拜托你啦。」

找回那张照片，看看她举起的画板上，究竟写着什么。

附件：`PakUnpacker_player.zip`，包含 `PakUnpacker.exe` 和 `flag.png.pak`。

运行环境：Windows x64。程序提供文件加密功能：

```text
PakUnpacker.exe --encrypt <输入文件> <输出文件>
```

运行后会要求输入 64 位十六进制 key。请分析程序，还原附件中的图片，提交画板上的完整 flag；保留原有大小写。

Flag 格式：`SYC{...}`。


## 归档文件

本目录保留原题附件，`wp.md` 为现有官方题解；`src/` 为出题源码及配套材料。
