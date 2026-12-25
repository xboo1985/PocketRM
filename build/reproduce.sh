#!/bin/bash
# 一键复现：配置 + 编译 PocketRM 运行时
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"

# 1. 配置 meson 交叉构建
bash "$HERE/build-config.sh"

# 2. 编译
ninja -C "$ROOT/build-arm64"

echo "完成：$ROOT/build-arm64/mkxp-z.aarch64"
