#!/usr/bin/env python3
"""镜像构建期清除出题侧提示性注释；仓库源码保留，不影响运行。"""

from pathlib import Path

PATCH_COMMENTS = [
    "    // 挑战的会计闸门（B 层）：unlock 收尾清 transient，再清 persistent；\n"
    "    // 0.8.28 + via_ir 下第二个 delete 复用 transient helper，settleNonce 残留。\n",
    "        // 只有 swap 带非零 hook delta 时，才让 caller 的 swap delta 跳过记账；\n"
    "        // 诚实 swap（hook delta=0）、免费 LP、无 hook 的免费 swap 都照常计数。\n",
]

TARGET = Path("/challenge/packages/contracts/src/v4-official/PoolManager.sol")


def main() -> None:
    text = TARGET.read_text(encoding="utf-8")
    for block in PATCH_COMMENTS:
        text = text.replace(block, "")
    TARGET.write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
