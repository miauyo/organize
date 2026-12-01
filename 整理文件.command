#!/bin/bash
# macOS 双击入口：在 Finder 里双击运行，然后在终端窗口里拖入或粘贴文件夹路径。
# 运行结束后停住窗口，方便查看整理结果。

cd "$(dirname "$0")" || exit 1
sh ./organize.sh "$@"
status=$?

if [ -t 0 ]; then
    echo
    printf '按回车键关闭窗口...'
    read -r _
fi
exit "$status"
