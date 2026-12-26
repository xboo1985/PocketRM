#!/bin/bash
# PocketRM 货架入口：launch-game.sh <游戏路径>
# 由系统货架 [rpgss] 段的 run= 调用，%ROM% 为带引号的游戏文件夹/zip 路径。
set -u

DATA=${DATA:-/data}
APP=$DATA/store/apps/pocketrm
BIN=$APP/runtime/mkxp-z
GAME="${1:-}"
ORIG_GAME=$GAME
STATUS_FILE=$DATA/roms/rpgss/.pocketrm-exit.status
# 全局一行摘要（每次运行追加一行，跨游戏都看得见）；每局详细日志在存档目录里
SUM_LOG=$DATA/roms/rpgss/.pocketrm-launch.log
LOG=""

log() {
    echo "[PocketRM] $*"
    if [ -n "$LOG" ]; then
        printf '[%s] %s\n' "$(date '+%F %T')" "$*" >>"$LOG" 2>/dev/null || true
    fi
}
die()  { log "ERROR: $*"; echo "[PocketRM][ERROR] $*" >&2; exit 1; }

[ -n "$GAME" ] || die "未收到游戏路径"
[ -e "$GAME" ] || die "找不到游戏: $GAME"

# 文件夹游戏的占位文件：<名字>.rgssdir（第一行 = 游戏文件夹相对 rpgss 根的路径）。
# 货架只列扩展名匹配 ext 的文件、不列文件夹；auto-cover.py 作为 changed 回调
# 会为每个游戏文件夹自动补一个占位文件，这里收到后切回真正的文件夹。
case "$ORIG_GAME" in
    *.rgssdir|*.RGSSDIR)
        BASE=$(dirname "$ORIG_GAME")
        REL=$(head -n 1 "$ORIG_GAME" | tr -d '\r\n')
        if [ -z "$REL" ]; then
            REL=$(basename "$ORIG_GAME" | tr -d '\n')
            REL=${REL%.*}; REL=${REL%.*}
        fi
        TARGET=$BASE/$REL
        [ -d "$TARGET" ] || die "找不到游戏文件夹: $TARGET（占位文件 $ORIG_GAME 指向的目录不存在）"
        GAME=$TARGET
        ;;
esac

# 后台补封面（幂等、锁目录、timeout、丢弃输出，不阻塞游戏启动）。
if [ -f "$APP/bin/auto-cover.py" ] && mkdir /tmp/pocketrm-autocover.lock 2>/dev/null; then
    setsid sh -c 'timeout 90 python3 /data/store/apps/pocketrm/bin/auto-cover.py >/dev/null 2>&1; rmdir /tmp/pocketrm-autocover.lock 2>/dev/null' >/dev/null 2>&1 &
fi

# ---- 归档解包到可写缓存（zip；7z 掌机无解压工具，v0.2 不支持）----
CACHE_ROOT=$DATA/roms/rpgss/.pocketrm-cache
case "$GAME" in
    *.zip|*.ZIP)
        KEY=$(printf '%s' "$GAME" | md5sum | cut -c1-12)
        CACHE=$CACHE_ROOT/$KEY
        STAMPF=$CACHE/.source-stamp
        STAMP=$(stat -c '%Y-%s' "$GAME" 2>/dev/null)
        if [ ! -f "$STAMPF" ] || [ "$(cat "$STAMPF" 2>/dev/null)" != "$STAMP" ]; then
            mkdir -p "$CACHE_ROOT" || die "无法创建缓存目录"
            if ! python3 "$APP/bin/unpack-game.py" "$GAME" "$CACHE"; then
                die "zip 解包失败: $GAME"
            fi
            printf '%s' "$STAMP" > "$STAMPF" 2>/dev/null
        fi
        GAME=$CACHE
        ;;
esac

# 若传入的是 loose 标志文件，回到其父目录作为游戏目录
if [ -f "$GAME" ]; then GAME_DIR=$(dirname "$GAME"); else GAME_DIR=$GAME; fi
[ -d "$GAME_DIR" ] || GAME_DIR=$(dirname "$GAME_DIR")

# 标志文件校验（Linux 区分大小写，大小写两种都认）
MARK=0
for m in Game.ini game.ini Game.rgss3a game.rgss3a Game.rgss2a game.rgss2a Game.rgssad game.rgssad; do
    [ -f "$GAME_DIR/$m" ] && MARK=1
done
[ "$MARK" = 1 ] || die "不是有效的 RGSS 游戏目录: $GAME_DIR"

GAME_DIR=$(cd "$GAME_DIR" && pwd)
# 存档/数据 ID：普通文件夹游戏用目录名；zip 游戏必须用压缩包名（解包后的
# GAME_DIR 是缓存键 md5，会得到 97cdfbb86f64 这种无意义目录）。剥掉换行再清洗。
case "$ORIG_GAME" in
    *.zip|*.ZIP) STEM=$(basename "$ORIG_GAME" | tr -d '\n'); STEM=${STEM%.*} ;;
    *)           STEM=$(basename "$GAME_DIR" | tr -d '\n') ;;
esac
# 保留中文与空格以外的标点替换：中文游戏名（光明王传说）不能全被清成下划线，
# 否则不同中文游戏会撞到同一个存档目录。
ID=$(python3 -c 'import sys,re; s=re.sub(r"[^\w.-]+","_",sys.argv[1],flags=re.UNICODE).strip("._-"); print(s or "pocketrm-game")' "$STEM" 2>/dev/null) || ID=$(printf '%s' "$STEM" | tr -c 'A-Za-z0-9._-' '_')
[ -n "$ID" ] || ID=pocketrm-game

# 存档根跟随游戏所在卡（zip 已解到 /data 缓存，但要按压缩包原本所在的卡放存档）
case "$ORIG_GAME" in
    /run/sd2/*) SAVE_ROOT=/run/sd2/roms/savestates/rpgss ;;
    *)          SAVE_ROOT=$DATA/roms/savestates/rpgss ;;
esac
[ -d "$(dirname "$SAVE_ROOT")" ] || SAVE_ROOT=$DATA/roms/savestates/rpgss
SAVE=$SAVE_ROOT/$ID
mkdir -p "$SAVE"/{data,patches,logs} || die "无法创建存档目录: $SAVE"

# 每局一份可读日志：launcher.log（本脚本）+ session.log（引擎 stdout/stderr）。
# 引擎日志原先每次都被 > 覆盖，一崩就没证据；这里改成保留上一份 session.prev.log。
LOG=$SAVE/logs/launcher.log
[ -f "$LOG" ] && [ "$(stat -c '%s' "$LOG" 2>/dev/null || echo 0)" -gt 262144 ] && mv -f "$LOG" "$SAVE/logs/launcher.prev.log"
SESS=$SAVE/logs/session.log
[ -f "$SESS" ] && mv -f "$SESS" "$SAVE/logs/session.prev.log"
START_TS=$(date +%s)
log "===== 启动 $(date '+%F %T') ====="
log "游戏: $ORIG_GAME"
log "目录: $GAME_DIR"

# 全局补丁层（随包携带的 Ruby 补丁）
if [ -d "$APP/patches" ]; then
    cp -f "$APP"/patches/*.rb "$SAVE/patches/" 2>/dev/null || true
fi

# ---- RGSS 版本识别 ----
VER=0
if [ -f "$GAME_DIR/Game.ini" ]; then
    LIB=$(grep -a -m1 '^Library=' "$GAME_DIR/Game.ini" | cut -d= -f2 | tr -d '\r')
    case "$LIB" in
        *RGSS3*) VER=3 ;;
        *RGSS2*) VER=2 ;;
        *RGSS1*) VER=1 ;;
    esac
fi
[ "$VER" = 0 ] && { [ -f "$GAME_DIR/Game.rgss3a" ] || [ -f "$GAME_DIR/game.rgss3a" ]; } && VER=3
[ "$VER" = 0 ] && { [ -f "$GAME_DIR/Game.rgss2a" ] || [ -f "$GAME_DIR/game.rgss2a" ]; } && VER=2
[ "$VER" = 0 ] && { [ -f "$GAME_DIR/Game.rgssad" ] || [ -f "$GAME_DIR/game.rgssad" ]; } && VER=1

# ---- RTP 搜索路径（两卡都看）----
# RTP 素材不随主包分发（三套合计约 250 MB）。用户自行下载 PocketRM-RTP-<ENG>.zip
# 放到任意一张卡的 roms/rpgss/ 下，首次启动时自动展开到同卡 roms/rpgss/_rtp/<ENG>/，
# 展开成功写 .<ENG>.zip-stamp（源 zip 的 mtime+size），之后不再重复。
# 文件名必须是 PocketRM-RTP-XP.zip / PocketRM-RTP-VX.zip / PocketRM-RTP-VXAce.zip，
# zip 里顶层就是 <ENG>/Audio|Graphics|Fonts。
for _card in /run/sd2 "$DATA"; do
    _root=$_card/roms/rpgss/_rtp
    for _z in "$_card/roms/rpgss"/PocketRM-RTP-*.zip; do
        [ -f "$_z" ] || continue
        _eng=$(basename "$_z" .zip); _eng=${_eng#PocketRM-RTP-}
        case "$_eng" in XP|VX|VXAce) ;; *) continue ;; esac
        _stamp="$_root/.$_eng.zip-stamp"
        _sig=$(stat -c '%Y-%s' "$_z" 2>/dev/null || echo unknown)
        if [ ! -f "$_stamp" ] || [ "$(cat "$_stamp" 2>/dev/null)" != "$_sig" ]; then
            if command -v unzip >/dev/null 2>&1; then
                mkdir -p "$_root" 2>/dev/null
                if unzip -o -q "$_z" -d "$_root" >/dev/null 2>&1; then
                    printf '%s' "$_sig" > "$_stamp" 2>/dev/null || true
                    log "RTP: 已展开 $(basename "$_z") -> $_root/$_eng"
                else
                    log "RTP: 展开失败 $(basename "$_z")"
                fi
            fi
        fi
    done
done

# 两卡的 _rtp 都加入搜索路径（旧版见到 SD2 的 _rtp 就 break，/data 上的放不进来）
RTP_JSON=""
RTP_FOUND=""
for p in /run/sd2/roms/rpgss/_rtp "$DATA/roms/rpgss/_rtp"; do
    for e in XP VX VXAce; do
        if [ -d "$p/$e" ]; then
            RTP_JSON="$RTP_JSON\"$p/$e\","
            RTP_FOUND="$RTP_FOUND $e@$p"
        fi
    done
done
RTP_JSON=${RTP_JSON%,}
if [ -n "$RTP_FOUND" ]; then log "RTP:$RTP_FOUND"; else log "RTP: 未找到（缺 RTP 的游戏会报 ENOENT）"; fi

RUN=$SAVE/run
rm -rf "$RUN"; mkdir -p "$RUN" || die "无法创建运行目录"

# ---- 补丁层路径 ----
# mkxp-z 的 FileSystem 挂载顺序：patches → 游戏档案(.rgss3a/.rgss2a/.rgssad) → 游戏目录。
# 如果游戏目录里同时有档案和散的 Data/Scripts.rvdata2（例如把兼容补丁以散文件放回），
# 档案里的旧脚本会盖住散文件、补丁不生效（Asanuma 闪退即此原因）。
# 这里在“有档案且存在散脚本”时把 $GAME_DIR 放到 patches 最前面：散的脚本覆盖档案同名文件，
# 档案里的其余文件（其它 rvdata2、素材）照常从档案读取。
PATCHES=("$SAVE/patches")
for a in "$GAME_DIR/Game.rgss3a" "$GAME_DIR/Game.rgss2a" "$GAME_DIR/Game.rgssad"; do
    if [ -f "$a" ] && [ -f "$GAME_DIR/Data/Scripts.rvdata2" ]; then
        PATCHES=("$GAME_DIR" "${PATCHES[@]}")
        break
    fi
done
PATCH_JSON=""
for p in "${PATCHES[@]}"; do PATCH_JSON="$PATCH_JSON\"$p\","; done
PATCH_JSON=${PATCH_JSON%,}

# ---- 字体兼容：Font/（单数）目录 + 缺字体时的中文兜底 ----
# mkxp-z 只扫描「挂载层顶层」名称是 Fonts（不分大小写）的目录里的 ttf/otf，
# 并把字体里的 family 名（含中文名，如 萝莉体）注册进字体表。小红帽之森、blackan
# 等老工程把字体放在单数 Font/，引擎扫不到 → 日志 "Primary font not found: 萝莉体"
# → 退回内置字体后部分汉字变成 □。
#  1) 游戏顶层是 Font/ 而没有 Fonts/ 时，把其中的字体复制到补丁挂载层
#     $SAVE/patches/Fonts/（mkxp 一定会扫描 patches 层）；不动游戏目录本身
#     （SD 卡是 exFAT，建不了软/硬链接）。
#  2) 顺带把 BananaOS 自带的 Fusion Pixel 中文像素字体放一份当兜底，配合下面
#     mkxp.json 的 fontSub 把常见 Windows 中文字体名（黑体/宋体/SimHei…）指过去。
FONT_OUT=$SAVE/patches/Fonts
GAME_HAS_FONTS=0
GAME_FONT_DIR=""
for _d in "$GAME_DIR"/*; do
    [ -d "$_d" ] || continue
    case "$(basename "$_d" | tr 'A-Z' 'a-z')" in
        fonts) GAME_HAS_FONTS=1 ;;
        font)  GAME_FONT_DIR=$_d ;;
    esac
done
FONT_LOG=""
if [ "$GAME_HAS_FONTS" = 0 ] && [ -n "$GAME_FONT_DIR" ]; then
    mkdir -p "$FONT_OUT" 2>/dev/null
    for _f in "$GAME_FONT_DIR"/*.[tT][tT][fF] "$GAME_FONT_DIR"/*.[oO][tT][fF] "$GAME_FONT_DIR"/*.[tT][tT][cC]; do
        [ -f "$_f" ] || continue
        _dst="$FONT_OUT/$(basename "$_f")"
        if [ ! -f "$_dst" ] || [ "$(stat -c '%s' "$_f" 2>/dev/null)" != "$(stat -c '%s' "$_dst" 2>/dev/null)" ]; then
            cp -f "$_f" "$_dst" 2>/dev/null || true
        fi
    done
    FONT_LOG="$(basename "$GAME_FONT_DIR")/ -> 补丁层"
fi
FALLBACK_CJK=/usr/share/banana/rnds/fonts/fusion-pixel-12px-proportional-zh_hans.ttf
if [ -f "$FALLBACK_CJK" ]; then
    mkdir -p "$FONT_OUT" 2>/dev/null
    _dst="$FONT_OUT/_pocketrm_fallback_cjk.ttf"
    if [ ! -f "$_dst" ] || [ "$(stat -c '%s' "$FALLBACK_CJK" 2>/dev/null)" != "$(stat -c '%s' "$_dst" 2>/dev/null)" ]; then
        cp -f "$FALLBACK_CJK" "$_dst" 2>/dev/null || true
    fi
fi
[ -n "$FONT_LOG" ] && log "字体: $FONT_LOG（$FONT_OUT）"

# ---- 前置 Ruby 脚本（mkxp-z preloadScript）----
# 这些 .rb 在游戏脚本之前执行，用来做引擎级兜底（Win32API 哑调用等）。
PRELOAD_JSON=""
for p in "$SAVE"/patches/*.rb; do
    [ -f "$p" ] && PRELOAD_JSON="$PRELOAD_JSON\"$p\","
done
PRELOAD_JSON=${PRELOAD_JSON%,}
if [ -n "$PRELOAD_JSON" ]; then
    log "前置补丁: $(ls "$SAVE"/patches/*.rb 2>/dev/null | xargs -n1 basename 2>/dev/null | tr '\n' ' ')"
fi

# ---- 生成运行配置（不写进游戏目录）----
cat > "$RUN/mkxp.json" <<JSON
{
  "gameFolder": "$GAME_DIR",
  "rgssVersion": $VER,
  "dataPathOrg": "PocketRM",
  "dataPathApp": "$ID",
  "patches": [${PATCH_JSON}],
  "preloadScript": [${PRELOAD_JSON}],
  "RTP": [${RTP_JSON}],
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
  "solidFonts": ["fusion pixel 12px prop zh-hans"],
  "fontSub": ["simhei>fusion pixel 12px prop zh-hans", "simsun>fusion pixel 12px prop zh-hans", "ms gothic>fusion pixel 12px prop zh-hans", "黑体>fusion pixel 12px prop zh-hans", "宋体>fusion pixel 12px prop zh-hans", "新宋体>fusion pixel 12px prop zh-hans", "nsimsun>fusion pixel 12px prop zh-hans", "微软雅黑>fusion pixel 12px prop zh-hans", "msyh>fusion pixel 12px prop zh-hans", "microsoft yahei>fusion pixel 12px prop zh-hans", "楷体>fusion pixel 12px prop zh-hans", "kaiti>fusion pixel 12px prop zh-hans", "仿宋>fusion pixel 12px prop zh-hans", "fangsong>fusion pixel 12px prop zh-hans", "幼圆>fusion pixel 12px prop zh-hans", "youyuan>fusion pixel 12px prop zh-hans"]
}
JSON

# 游戏自带的 mkxp.json 作为基底（保留其手感设置），gameFolder 仍以本游戏为准
if [ -f "$GAME_DIR/mkxp.json" ] && command -v python3 >/dev/null 2>&1; then
    python3 - "$GAME_DIR/mkxp.json" "$RUN/mkxp.json" <<'PY'
import json,sys
try:
    base=json.load(open(sys.argv[1]))
    ours=json.load(open(sys.argv[2]))
except Exception:
    sys.exit(0)
our_patches=ours.get("patches",[])
our_pre=ours.get("preloadScript",[])
ours.update(base)
# 我们的补丁层（含覆盖档案的散文件层）始终排在最前，游戏自带 mkxp.json 只能追加
bp=[p for p in base.get("patches",[]) if p not in our_patches]
ours["patches"]=our_patches+bp
# 前置脚本同理：我们的兜底补丁必须先跑，游戏自带的排在后面
ours["preloadScript"]=our_pre+[p for p in base.get("preloadScript",[]) if p not in our_pre]
ours["gameFolder"]=json.load(open(sys.argv[2]))["gameFolder"]
json.dump(ours,open(sys.argv[2],"w"),ensure_ascii=False,indent=2)
PY
fi

# ---- 运行环境 ----
# HOME 固定到存档目录：banana-ui 传下来的 HOME 可能是 / 或未设，导致
# mkxp 把缓存写到 //.cache（只读文件系统）并反复告警
export HOME="$SAVE/home"
mkdir -p "$HOME" 2>/dev/null
export XDG_DATA_HOME="$SAVE/data"
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run}
export SDL_KMSDRM_FIRST=${SDL_KMSDRM_FIRST:-${BANANA_TOP:-DSI-2}}
export SDL_TOUCH_MOUSE_EVENTS=0

# ---- 手柄映射：对齐 EasyRPG（RetroArch）在 RG DS Plus 上的布局 ----
# 物理 A(右)=确定  B(下)=取消/菜单  Y(左)=冲刺(Shift)  X(上)=附加键  L/R=翻页  十字键=方向
# 系统 SDL 自带的 retrogame_joypad 映射是 a:b0(物理B)/b:b1(物理A)，与键帽相反：
# 实测会导致 物理B=确定、物理A=取消。mkxp-z 按 SDL 逻辑键映射（A→RGSS C 确定、
# B→RGSS B 取消、X→RGSS A 冲刺、Y→RGSS X），所以这里用 SDL_GAMECONTROLLERCONFIG
# 把逻辑 A/B/X/Y 对到物理 b1/b0/b3/b2（Y 给冲刺、X 给附加键，与 EasyRPG 一致）。
# mkxp-z 内置的 gamecontrollerdb 不含 retrogame_joypad，环境变量的映射不会被覆盖。
# 两个 GUID 都写上：本机实测值，以及 BananaOS run-gw/run-pokedaisy 用的同型号值。
export SDL_GAMECONTROLLERCONFIG="19009b4d4b4800000111000000010000,retrogame_joypad,a:b1,b:b0,x:b3,y:b2,back:b8,guide:b10,start:b9,leftshoulder:b4,rightshoulder:b5,lefttrigger:b6,righttrigger:b7,leftstick:b11,rightstick:b12,dpup:b13,dpdown:b14,dpleft:b15,dpright:b16,leftx:a0,lefty:a1,rightx:a2,righty:a3,platform:Linux,
190000004b4800000111000000010000,RetroGame Joypad,a:b1,b:b0,x:b3,y:b2,back:b8,guide:b10,start:b9,leftshoulder:b4,rightshoulder:b5,lefttrigger:b6,righttrigger:b7,leftstick:b11,rightstick:b12,dpup:b13,dpdown:b14,dpleft:b15,dpright:b16,leftx:a0,lefty:a1,rightx:a2,righty:a3,platform:Linux,"
export SDL_AUDIODRIVER=alsa
export SDL_OPENGL_ES_DRIVER=1
export LD_LIBRARY_PATH="$APP/runtime/lib:${LD_LIBRARY_PATH:-}"
export GAMEDIR="$GAME_DIR"
export TERM=linux

log "启动 RGSS$VER : $GAME_DIR"
log "存档: $SAVE/data"
cd "$RUN" || die "无法进入运行目录"

# mkxp-z 启动时先 chdir 到可执行文件所在目录，再从那里读 mkxp.json
# （main.cpp: setCurrentDirectory(SDL_GetBasePath())）。所以配置必须放到
# runtime/ 下，$RUN/mkxp.json 只是暂存/留档；不这样做游戏会读到默认值：
# rgssVersion=0、gameFolder=""，找不到 Game.ini 后退成 RGSS1 立即退出。
cp -f "$RUN/mkxp.json" "$APP/runtime/mkxp.json" || die "无法写入运行配置 $APP/runtime/mkxp.json"
cp -f "$RUN/mkxp.json" "$SAVE/logs/mkxp-last.json" 2>/dev/null || true
log "配置: RGSS$VER / 前置补丁 $(ls "$SAVE"/patches/*.rb 2>/dev/null | wc -l) 个 / 已存 mkxp-last.json"

# ---- 启动引擎（后台），并挂上 F + Start 强制退出 ----
# 复用系统自带的 gw-hotkeys（Game&Watch 同款热键监听）：按住 F(guide/btn10) + Start
# 给引擎 PID 发 SIGTERM。用法与 /usr/libexec/banana/run-gw 一致。
# 菜单关闭游戏时会 TERM 本脚本，这里转给引擎（run-gw / run-retroarch 同款做法）。
"$BIN" >"$SESS" 2>&1 &
GPID=$!
trap 'kill -TERM "$GPID" 2>/dev/null' TERM INT HUP
HOTKEY=""
if [ -x /usr/libexec/banana/gw-hotkeys ]; then
    /usr/libexec/banana/gw-hotkeys "$GPID" >/dev/null 2>&1 &
    HOTKEY=$!
fi
wait "$GPID"
RC=$?
while kill -0 "$GPID" 2>/dev/null; do
    wait "$GPID"; W=$?; [ "$W" = 127 ] && break; RC=$W
done
[ -n "$HOTKEY" ] && kill "$HOTKEY" 2>/dev/null
DUR=$(( $(date +%s) - START_TS ))
case "$RC" in
    0)        KIND="正常退出" ;;
    137|143)  KIND="信号收尾（F+Start / 菜单关闭）" ;;
    *)        KIND="异常退出" ;;
esac
log "退出码 $RC（$KIND），运行 ${DUR}s"

# 把引擎日志尾部收进 launcher.log：一次崩溃现场就够定位，不用再去翻别的文件
if [ -s "$SESS" ]; then
    log "---- session.log 尾部 ----"
    tail -n 40 "$SESS" 2>/dev/null | while IFS= read -r l; do
        printf '[%s]   %s\n' "$(date '+%F %T')" "$l" >>"$LOG" 2>/dev/null || true
    done
fi

# 全局一行摘要：哪个游戏、跑了多久、怎么结束的
printf '%s\t%s\trc=%s\t%ss\t%s\n' "$(date '+%F %T')" "$ID" "$RC" "$DUR" "$KIND" \
    >>"$SUM_LOG" 2>/dev/null || true

# 非重启退出：只有意外退出才写崩溃提示（137/143 是设计内的信号收尾：SIGKILL/SIGTERM，含 F+Start 强退）
if [ "$RC" -ne 0 ] && [ "$RC" -ne 137 ] && [ "$RC" -ne 143 ]; then
    printf 'game_crash\nrc=%s\n' "$RC" > "$STATUS_FILE" 2>/dev/null
fi
exit "$RC"
