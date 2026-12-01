#!/usr/bin/env sh
# 文件分类整理工具 —— macOS / Linux 启动脚本
#
# 用法：
#   ./organize.sh                     交互模式：按提示拖入或粘贴文件夹路径
#   ./organize.sh ~/Downloads         直接整理指定文件夹（仍会先预览并确认）
#   ./organize.sh --list              透传参数给 organize.py（--undo 等同样适用）
#
# 需要 Python 3.8 以上；可用 PYTHON=/path/to/python3 ./organize.sh 指定解释器。

set -u

# 取脚本所在目录（不依赖 dirname，BusyBox 等精简环境也能用）
case "$0" in
    */*)
        SCRIPT_DIR=${0%/*}
        [ -n "$SCRIPT_DIR" ] || SCRIPT_DIR=/
        ;;
    *)
        SCRIPT_DIR=.
        ;;
esac
SCRIPT_DIR=$(CDPATH= cd -P -- "$SCRIPT_DIR" && pwd)

find_python() {
    for candidate in "${PYTHON:-}" python3 python; do
        [ -n "$candidate" ] || continue
        if command -v "$candidate" >/dev/null 2>&1 &&
            "$candidate" -c 'import sys; raise SystemExit(0 if sys.version_info >= (3, 8) else 1)' >/dev/null 2>&1; then
            printf '%s\n' "$candidate"
            return 0
        fi
    done
    return 1
}

if ! PYTHON_BIN=$(find_python); then
    cat >&2 <<'EOF'
Python 3.8+ was not found in PATH.
  macOS: brew install python3，或从 https://www.python.org/downloads/ 安装
  Linux: 用发行版的包管理器安装 python3（如 sudo apt install python3）
EOF
    exit 1
fi

case "${1:-}" in
    "")
        exec "$PYTHON_BIN" "$SCRIPT_DIR/organize.py" --apply --dedupe --interactive
        ;;
    -*)
        # 第一个参数是选项时原样透传，方便 ./organize.sh --list / --undo ...
        exec "$PYTHON_BIN" "$SCRIPT_DIR/organize.py" "$@"
        ;;
    *)
        # 第一个参数是文件夹时，附加的选项（如 --no-rename）也一并传给 organize.py
        exec "$PYTHON_BIN" "$SCRIPT_DIR/organize.py" --apply --dedupe --interactive "$@"
        ;;
esac
