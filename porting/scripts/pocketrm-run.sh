#!/bin/bash
# PocketRM 游戏启动器：pocketrm-run.sh <游戏目录> [游戏ID]
set -u

SELF_DIR="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$SELF_DIR/.." && pwd)"
BIN="$ROOT/runtime/mkxp-z"
GAME="${1:-}"
ID="${2:-}"

log()  { echo "[PocketRM] $*"; }
die()  { echo "[PocketRM][ERROR] $*" >&2; exit 1; }

[ -n "$GAME" ] || die "用法: pocketrm-run.sh <游戏目录> [游戏ID]"
[ -d "$GAME" ] || die "找不到游戏目录: $GAME"
[ -x "$BIN" ]  || die "运行时缺失: $BIN"

GAME="$(cd "$GAME" && pwd)"
[ -n "$ID" ] || ID="$(basename "$GAME" | tr -c 'A-Za-z0-9._-' '_')"

# —— 存档根：跟随游戏所在卡 ——
case "$GAME" in
    /run/sd2/*) SAVE_ROOT="/run/sd2/roms/savestates/rpgss" ;;
    *)          SAVE_ROOT="/data/roms/savestates/rpgss" ;;
esac
[ -d "$(dirname "$SAVE_ROOT")" ] || SAVE_ROOT="/data/roms/savestates/rpgss"
SAVE="$SAVE_ROOT/$ID"
mkdir -p "$SAVE"/{data,patches,logs} || die "无法创建存档目录: $SAVE"

RUN="$SAVE/run"
rm -rf "$RUN"; mkdir -p "$RUN" || die "无法创建运行目录"

# —— 补丁层 ——
if [ -d "$ROOT/patches" ]; then
    cp -f "$ROOT"/patches/*.rb "$SAVE/patches/" 2>/dev/null
fi

# —— 识别 RGSS 版本 ——
VER=0
if [ -f "$GAME/Game.ini" ]; then
    LIB="$(grep -a -m1 '^Library=' "$GAME/Game.ini" | cut -d= -f2 | tr -d '\r')"
    case "$LIB" in
        *RGSS3*) VER=3 ;;
        *RGSS2*) VER=2 ;;
        *RGSS1*) VER=1 ;;
    esac
fi
[ "$VER" = 0 ] && [ -f "$GAME/Game.rgss3a" ] && VER=3
[ -f "$GAME/Game.rgssad" ] && [ "$VER" = 0 ] && VER=1

# —— RTP 搜索路径 ——
RTP_JSON=""
for p in /run/sd2/roms/rpgss/_rtp /data/roms/rpgss/_rtp; do
    if [ -d "$p" ]; then
        RTP_JSON="\"$p/XP\",\"$p/VX\",\"$p/VXAce\","
        break
    fi
done

# —— 生成运行配置（不进游戏目录）——
cat > "$RUN/mkxp.json" <<JSON
{
  "gameFolder": "$GAME",
  "rgssVersion": $VER,
  "dataPathOrg": "PocketRM",
  "dataPathApp": "$ID",
  "patches": ["$SAVE/patches"],
  "RTP": [${RTP_JSON%,}],
  "windowTitle": "PocketRM",
  "fullscreen": true,
  "winResizable": false,
  "fixedAspectRatio": true,
  "smoothScaling": 1,
  "bitmapSmoothScaling": 1,
  "vsync": true,
  "fixedFramerate": 60,
  "frameSkip": false,
  "enableReset": false,
  "enableSettings": true,
  "anyAltToggleFS": false,
  "allowSymlinks": true,
  "displayFPS": false,
  "solidFonts": ["wqy-microhei", "wenquanyi micro hei", "noto sans cjk sc"],
  "fontSub": ["simhei=wqy-microhei", "simsun=wqy-microhei", "ms gothic=wqy-microhei"]
}
JSON

# 游戏自带的 mkxp.json 优先做基底（保留其手感设置）
if [ -f "$GAME/mkxp.json" ] && command -v python3 >/dev/null 2>&1; then
    python3 - "$GAME/mkxp.json" "$RUN/mkxp.json" <<'PY'
import json,sys
try:
    base=json.load(open(sys.argv[1]))
    ours=json.load(open(sys.argv[2]))
except Exception:
    sys.exit(0)
ours.update(base)
ours["gameFolder"]=json.load(open(sys.argv[2]))["gameFolder"]
json.dump(ours,open(sys.argv[2],"w"),ensure_ascii=False,indent=2)
PY
fi

# —— 运行环境 ——
export XDG_DATA_HOME="$SAVE/data"
export SDL_KMSDRM_FIRST="${SDL_KMSDRM_FIRST:-${BANANA_TOP:-DSI-2}}"
export SDL_TOUCH_MOUSE_EVENTS=0
export SDL_AUDIODRIVER=alsa
export SDL_OPENGL_ES_DRIVER=1
export LD_LIBRARY_PATH="$ROOT/runtime/lib:${LD_LIBRARY_PATH:-}"
export GAMEDIR="$GAME"

log "启动 RGSS$VER : $GAME"
log "存档: $SAVE/data"
cd "$RUN" || die "无法进入运行目录"

"$BIN" 2>&1 | tee "$SAVE/logs/session.log"
RC=${PIPESTATUS[0]}
log "退出码 $RC"
exit $RC
