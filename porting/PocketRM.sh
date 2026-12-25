#!/bin/bash
# PocketRM — RPG Maker XP / VX / VX Ace 运行时（mkxp-z 引擎）
# BananaOS ports 入口脚本
set -u

SELF_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$SELF_DIR" || exit 1

# 自愈：脚本必须 LF、可执行
[ -x "$SELF_DIR/scripts/pocketrm-run.sh" ] && chmod +x "$SELF_DIR/scripts/pocketrm-run.sh" 2>/dev/null

# 运行环境
export HOME="${HOME:-/data/home}"
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/run}"
export SDL_KMSDRM_FIRST="${SDL_KMSDRM_FIRST:-${BANANA_TOP:-DSI-2}}"
export SDL_TOUCH_MOUSE_EVENTS=0
export SDL_AUDIODRIVER=alsa
export SDL_OPENGL_ES_DRIVER=1
export TERM=linux
export PYSDL2_DLL_PATH="${PYSDL2_DLL_PATH:-/usr/lib}"

mkdir -p "$SELF_DIR/logs"
LOG="$SELF_DIR/logs/pocketrm-last.log"

if [ -x "$SELF_DIR/scripts/pocketrm-ui.py" ]; then
    "$SELF_DIR/scripts/pocketrm-ui.py" 2>&1 | tee "$LOG"
else
    # 无启动器时，直接跑游戏目录里第一个游戏（调试用）
    GAME="$(ls -d /run/sd2/roms/rpgss/*/ 2>/dev/null | head -1)"
    "$SELF_DIR/scripts/pocketrm-run.sh" "$GAME" 2>&1 | tee "$LOG"
fi
