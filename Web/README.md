# GeekChallenge2026 Web

本目录收录本次归档的 7 道 Web 题，按官方 Writeup 中的实际周次整理。

| 周次 | 题目 | 考点 | WP |
| --- | --- | --- | --- |
| Week1 | [术之尽头](Week1/术之尽头/) | PHP 文件包含、data 协议、通配符参数注入 | [wp.md](Week1/术之尽头/wp.md) |
| Week1 | [丹特丽安の書架](Week1/丹特丽安の書架/) | 空格过滤、布尔盲注 | [wp.md](Week1/丹特丽安の書架/wp.md) |
| Week2 | [三真借宝法](Week2/三真借宝法/) | 存储型 XSS、JSONP、CSP 绕过 | [wp.md](Week2/三真借宝法/wp.md) |
| Week2 | [丹特丽安の書架_revenge](Week2/丹特丽安の書架_revenge/) | 无列名注入、MySQL 8 派生表列别名 | [wp.md](Week2/丹特丽安の書架_revenge/wp.md) |
| Week3 | [pickle_40K](Week3/pickle_40K/) | 受限 Pickle、对象恢复链、路径穿越 | [wp.md](Week3/pickle_40K/wp.md) |
| Week4 | [gateway_dashboard](Week4/gateway_dashboard/) | Git 产物泄露、签名伪造、越权、SQLi、SSRF | [wp.md](Week4/gateway_dashboard/wp.md) |
| Week4 | [RCE_all](Week4/RCE_all/) | PHP2Shell、内存破坏、worker 亲和 | [wp.md](Week4/RCE_all/wp.md) |

## 目录约定

每道题目录仅保留 `source/`（题目源码及原部署文件）和 `wp.md`（对应官方题解）。本文件是 Web 分类索引，不是题目目录模板。

WP 对应[第十七届极客大挑战官方 Writeup](https://h0lm2pyudgf.feishu.cn/wiki/LuuVweNlaiRzlRkMuVqcSVcWnyl)，使用其本地 Markdown 导出稿。只提取上述 7 题；这些章节没有引用导出包里的图片或附件，不混入其他题目的配图。

`source/` 保留原源码及部署文件，不混入旧版 WP、历史前端备份、上传平台操作笔记、node_modules 或 Python 缓存。题目内置的开发密码和 gateway 的泄露用 Git 对象包属于题目逻辑，保留原样。

## 复现与验证

- 容器需要 Docker Engine（Linux 容器）和 Docker Compose v2；部署细节以各题 `source/` 中的原文件为准。
- 动态 flag 通过环境变量 `FLAG` 注入，不能把开发占位值当作比赛真实答案。
- gateway_dashboard 和 RCE_all 的原部署文件存在复现差异，详见 [归档说明](ARCHIVE_NOTES.md)。
- 本次整理不代表已经重新构建并完整实测所有容器。验证范围及静态检查结果见 [归档说明](ARCHIVE_NOTES.md)。

## 提交到官方仓库

此目录本身就是官方仓库中的 `Web/`，不是仓库根目录。将 `Week1/` 至 `Week4/`、本 README 和归档说明放入 Fork 的 `Web/` 下，不要形成 `Web/Web/`。

`.archive-work/` 只保存本地导出原稿、整理脚本和校验记录，不提交、不上传。不要直接拖拽整个目录上传隐藏工作文件；建议使用 Git 提交或仅选择上述公开文件。
