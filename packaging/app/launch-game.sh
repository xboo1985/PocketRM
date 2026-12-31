#!/bin/bash
# 自保护：若被 busybox sh(ash) 调用，自动用 bash 重入（脚本含数组与 {} 展开）
if [ -z "${BASH_VERSION:-}" ]; then exec /bin/bash "$0" "$@"; fi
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
rm -f "$STATUS_FILE" "$SAVE/logs/last-error.txt" 2>/dev/null || true
log "===== 启动 $(date '+%F %T') ====="
log "游戏: $ORIG_GAME"
log "目录: $GAME_DIR"

# 全局补丁层（随包携带的 Ruby 补丁）
# 先清理上次遗留的 .rb，防止旧版本删过/改过名的补丁残留后继续被 preload
if [ -d "$APP/patches" ]; then
    rm -f "$SAVE"/patches/*.rb 2>/dev/null || true
    cp -f "$APP"/patches/*.rb "$SAVE/patches/" 2>/dev/null || true
fi

# ---- RGSS 版本识别（与启动器/补封面共用 engine_probe.py，口径一致）----
VER=0
if [ -f "$APP/bin/engine_probe.py" ]; then
    VER=$(python3 "$APP/bin/engine_probe.py" --ver "$GAME_DIR" 2>/dev/null || echo 0)
fi
case "$VER" in 1|2|3) ;; *) VER=0 ;; esac
# RGSS1 顶层 self=nil（mkxp-z 还原 XP 语义），MRI Ruby 3.x 的 nil 已冻结：
# 015-rgss1-nil-self.rb 仅在 RGSS1 下把顶层 @ivar 改写成可写的全局变量。
[ "$VER" = 1 ] && export POCKETRM_RGSS1_NIL_SELF=1
# 让按引擎版本分流的前置补丁（如 002-viewport-dispose.rb）识别当前 RGSS 版本
export POCKETRM_RGSS_VER=$VER
# 未识别到明确特征时的兜底（仅针对 RGSS 目录特征）
if [ "$VER" = 0 ]; then
    if [ -f "$GAME_DIR/Game.ini" ]; then
        LIB=$(grep -a -m1 '^Library=' "$GAME_DIR/Game.ini" | cut -d= -f2 | tr -d '\r' | tr 'a-z' 'A-Z')
        case "$LIB" in
            *RGSS3*) VER=3 ;;
            *RGSS2*) VER=2 ;;
            *RGSS1*) VER=1 ;;
        esac
    fi
    [ "$VER" = 0 ] && { [ -f "$GAME_DIR/Game.rgss3a" ] || [ -f "$GAME_DIR/game.rgss3a" ]; } && VER=3
    [ "$VER" = 0 ] && { [ -f "$GAME_DIR/Game.rgss2a" ] || [ -f "$GAME_DIR/game.rgss2a" ]; } && VER=2
    [ "$VER" = 0 ] && { [ -f "$GAME_DIR/Game.rgssad" ] || [ -f "$GAME_DIR/game.rgssad" ]; } && VER=1
fi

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
# 必须校验 Graphics 目录真实存在且至少有一个文件：只解压了空目录骨架的“空壳 RTP”跳过
RTP_JSON=""
RTP_FOUND=""
for p in /run/sd2/roms/rpgss/_rtp "$DATA/roms/rpgss/_rtp"; do
    for e in XP VX VXAce; do
        if [ -d "$p/$e" ]; then
            if [ -d "$p/$e/Graphics" ] && [ -n "$(find "$p/$e/Graphics" -type f -print -quit 2>/dev/null)" ]; then
                RTP_JSON="$RTP_JSON\"$p/$e\","
                RTP_FOUND="$RTP_FOUND $e@$p"
            else
                log "RTP: 跳过空壳目录 $p/$e（Graphics 无素材文件）"
            fi
        fi
    done
done
RTP_JSON=${RTP_JSON%,}
if [ -n "$RTP_FOUND" ]; then log "RTP:$RTP_FOUND"; else log "RTP: 未找到（缺 RTP 的游戏会报 ENOENT；可在启动器 设置→在线安装 RTP 下载补齐）"; fi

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

# ---- 上屏原生 1024x768 分辨率适配 ----
# 掌机 DSI 面板原生 1024x768，RGSS1 游戏脚本按 640x480 坐标布局。
# 启用 mkxp-z 的 enableHires + framebufferScalingFactor=SCREEN_W/640（1.6）：
# defScreenW/H 让 SDL 按面板原生分辨率建窗，引擎以真实 1024x768 帧缓冲渲染，
# 把 640x480 逻辑坐标等比放大 1.6 倍铺满整屏，画面完整无裁切、无二次缩放失配。
# 注意：不能只设 defScreenW/H 而关闭 enableHires，否则帧缓冲仍是 640x480，
# 游戏内按 1024x768 布置的标题/立绘会被裁切（已真机抓帧证实）。
# enableHires 带来的额外开销由 021-gc-tune.rb 消除每秒全量 GC 的主瓶颈抵消。
SCREEN_W=640
SCREEN_H=480
PANEL_MODE=$(head -n 1 /sys/class/drm/card0-DSI-2/modes 2>/dev/null || true)
case "$PANEL_MODE" in
    [0-9]*x[0-9]*)
        _sw=${PANEL_MODE%x*}; _sh=${PANEL_MODE#*x}
        case "$_sw$_sh" in *[!0-9]*) ;; *) SCREEN_W=$_sw; SCREEN_H=$_sh ;; esac
        ;;
esac
HIRES_FACTOR=1.0
POCKETRM_SCREEN_FIT=0
if [ "$SCREEN_W" -gt 640 ] && [ "$SCREEN_H" -gt 480 ] && [ "$VER" = 1 ]; then
    HIRES_FACTOR=$(awk "BEGIN{printf \"%.6f\", $SCREEN_W/640.0}")
    POCKETRM_SCREEN_FIT=1
fi
export POCKETRM_SCREEN_FIT POCKETRM_SCREEN_W="$SCREEN_W" POCKETRM_SCREEN_H="$SCREEN_H" POCKETRM_HIRES_FACTOR="$HIRES_FACTOR"

# ---- 生成运行配置（不写进游戏目录）----
# 快进（004-r2-fast-forward.rb）：fixedFramerate 必须设 0，否则 C++ setFrameRate 直接忽略
# 运行时改的 Graphics.frame_rate；vsync 必须 false，否则画面交换锁在屏幕 60Hz。
# 正常游玩仍由限帧器跑在默认 60fps，004 仅在按住 R2 时把 frame_rate 提到 4x 并开 frameskip。
cat > "$RUN/mkxp.json" <<JSON
{
  "gameFolder": "$GAME_DIR",
  "rgssVersion": $VER,
  "defScreenW": $SCREEN_W,
  "defScreenH": $SCREEN_H,
  "enableHires": true,
  "framebufferScalingFactor": $HIRES_FACTOR,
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
  "vsync": false,
  "fixedFramerate": 0,
  "frameSkip": false,
  "enableReset": false,
  "enableSettings": true,
  "anyAltToggleFS": false,
  "allowSymlinks": true,
  "displayFPS": false,
  "fontScale": 1.25,
  "solidFonts": ["fusion pixel 12px prop zh-hans"],
  "fontSub": ["simhei>fusion pixel 12px prop zh-hans", "simsun>fusion pixel 12px prop zh-hans", "ms gothic>fusion pixel 12px prop zh-hans", "黑体>fusion pixel 12px prop zh-hans", "宋体>fusion pixel 12px prop zh-hans", "新宋体>fusion pixel 12px prop zh-hans", "nsimsun>fusion pixel 12px prop zh-hans", "微软雅黑>fusion pixel 12px prop zh-hans", "msyh>fusion pixel 12px prop zh-hans", "microsoft yahei>fusion pixel 12px prop zh-hans", "楷体>fusion pixel 12px prop zh-hans", "kaiti>fusion pixel 12px prop zh-hans", "仿宋>fusion pixel 12px prop zh-hans", "fangsong>fusion pixel 12px prop zh-hans", "幼圆>fusion pixel 12px prop zh-hans", "youyuan>fusion pixel 12px prop zh-hans"]
}
JSON

# 游戏自带的 mkxp.json 作为基底（保留其手感设置），gameFolder 仍以本游戏为准。
# 注意：很多游戏自带的 mkxp.json 带 // 注释（Fanastasis 就是），Python json.loads 直接吃会报错。
# 这里先剥 // 行注释与尾逗号（保留字符串内的 https:// 等内容），再把相对路径的
# preloadScript / RTP / patches 按游戏目录转成绝对路径——因为引擎会把 cwd 切到 runtime/ 与 gameFolder，
# 相对路径若写错基准，Kawariki 预载补丁就会静默漏跑。RTP 保留游戏自带目录 + 我们的 _rtp 兜底。
if [ -f "$GAME_DIR/mkxp.json" ] && command -v python3 >/dev/null 2>&1; then
    python3 - "$GAME_DIR/mkxp.json" "$RUN/mkxp.json" "$GAME_DIR" <<'PY' || log "警告: 游戏自带 mkxp.json 合并失败（已用 PocketRM 默认配置）"
import json, re, sys, os, posixpath
base_p, run_p, game_dir = sys.argv[1], sys.argv[2], sys.argv[3]
game_dir_posix = posixpath.normpath(game_dir.replace("\\", "/"))
try:
    raw = open(base_p, encoding="utf-8", errors="replace").read()
    no_cmt = re.sub(r'("(?:\\.|[^"\\])*")|//[^\r\n]*',
                    lambda m: m.group(1) if m.group(1) else '', raw)
    no_cmt = re.sub(r'("(?:\\.|[^"\\])*")|,(?=\s*[}\]])',
                    lambda m: m.group(1) if m.group(1) else '', no_cmt)
    base = json.loads(no_cmt)
    ours = json.load(open(run_p, encoding="utf-8"))
except Exception as e:
    print("mkxp.json merge error: %s" % e, file=sys.stderr)
    sys.exit(1)

orig_game_folder = ours.get("gameFolder") or game_dir
our_patches = list(ours.get("patches", []))
our_pre = list(ours.get("preloadScript", []))
our_rtp = list(ours.get("RTP", []))
our_fontsub = list(ours.get("fontSub", []))

def abs_paths(entries, kind="file"):
    out = []
    for p in entries or []:
        if not isinstance(p, str) or not p:
            continue
        p = p.replace("\\", "/")
        if not p.startswith("/"):
            p = posixpath.normpath(posixpath.join(game_dir_posix, p))
        if kind == "file" and not os.path.isfile(p):
            print("mkxp.json merge: skip missing file %s" % p, file=sys.stderr)
            continue
        if kind == "dir" and not os.path.isdir(p):
            print("mkxp.json merge: skip missing dir %s" % p, file=sys.stderr)
            continue
        if p not in out:
            out.append(p)
    return out

ours.update(base)
# 我们的补丁层（含覆盖档案的散文件层）始终排在最前，游戏自带 mkxp.json 只能追加
ours["patches"] = list(dict.fromkeys(our_patches + abs_paths(base.get("patches", []), kind="dir")))
# 前置脚本同理：我们的兜底补丁必须先跑，游戏自带的（如 Kawariki preload.rb）转绝对路径后接上
pre_base = abs_paths(base.get("preloadScript", []))
ours["preloadScript"] = list(dict.fromkeys(our_pre + pre_base))
# 自带 RTP 目录放前面，_rtp 完整资源兜底放后面
rtp_base = abs_paths(base.get("RTP", []), kind="dir")
ours["RTP"] = list(dict.fromkeys(rtp_base + our_rtp))
if base.get("postloadScript"):
    ours["postloadScript"] = abs_paths(base.get("postloadScript"), kind="file")
# 字体替换表：游戏自己的映射在前，我们的中文字体兜底追加在后
ours["fontSub"] = list(dict.fromkeys(list(base.get("fontSub", []) or []) + our_fontsub))
ours["gameFolder"] = orig_game_folder
# 游戏自带 mkxp.json 若带 fixedFramerate/vsync 也不能覆盖我们的限帧器控制
ours["fixedFramerate"] = 0
ours["vsync"] = False
ours["frameSkip"] = False
# 上屏原生分辨率由 PocketRM 控制，游戏自带 mkxp.json 不得覆盖
ours["defScreenW"] = int(os.environ.get("POCKETRM_SCREEN_W", "640"))
ours["defScreenH"] = int(os.environ.get("POCKETRM_SCREEN_H", "480"))
ours["enableHires"] = os.environ.get("POCKETRM_SCREEN_FIT") == "1"
ours["framebufferScalingFactor"] = float(os.environ.get("POCKETRM_HIRES_FACTOR", "1.0"))
json.dump(ours, open(run_p, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
PY
fi

# ---- 读取启动器设置：画面缩放（next game 生效）与存档自动备份 ----
# 无 settings.json（用户尚未进过设置页）时也要按启动器 DEFAULT_SETTINGS 生效，
# 否则 UI 显示「最近邻 / 备份开」而实际跑的是模板 smoothScaling=1 且不备份。
if command -v python3 >/dev/null 2>&1; then
    python3 - "$APP/settings.json" "$RUN/mkxp.json" "$SAVE" <<'PY' || log "警告: 应用 settings.json 设置失败"
import json, os, sys, time, shutil
sp, mp, save = sys.argv[1], sys.argv[2], sys.argv[3]
cfg = {"scale_mode": "nearest", "font_scale": 1.25, "brightness": 60, "fps_limit": 60, "save_backup": True}
try:
    with open(sp, encoding="utf-8") as f:
        loaded = json.load(f)
    if isinstance(loaded, dict):
        for k, v in loaded.items():
            if v is not None:
                cfg[k] = v
except FileNotFoundError:
    pass
except Exception as e:
    print("read settings.json failed (fallback to defaults): %s" % e)

# 1. smoothScaling / bitmapSmoothScaling: nearest=0, smooth=1
try:
    m = json.load(open(mp, encoding="utf-8"))
    sm = 0 if cfg.get("scale_mode", "nearest") == "nearest" else 1
    m["smoothScaling"] = sm
    m["bitmapSmoothScaling"] = sm
    try:
        fs = float(cfg.get("font_scale", 1.25))
    except Exception:
        fs = 1.25
    m["fontScale"] = fs if 0.5 <= fs <= 3.0 else 1.25
    json.dump(m, open(mp, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
except Exception as e:
    print("apply scale_mode failed: %s" % e)

# 2. save auto-backup before launch (keep latest 5)
if cfg.get("save_backup", True):
    sdir = os.path.join(save, "data")
    if os.path.isdir(sdir):
        bdir = os.path.join(save, "save-backup")
        os.makedirs(bdir, exist_ok=True)
        stamp = time.strftime("%Y%m%d-%H%M%S")
        dst = os.path.join(bdir, stamp)
        n = 0
        try:
            for fn in os.listdir(sdir):
                fp = os.path.join(sdir, fn)
                if os.path.isfile(fp) and os.path.getsize(fp) < 32 * 1024 * 1024:
                    os.makedirs(dst, exist_ok=True)
                    shutil.copy2(fp, os.path.join(dst, fn))
                    n += 1
            if n == 0:
                shutil.rmtree(dst, ignore_errors=True)
            olds = sorted([d for d in os.listdir(bdir) if os.path.isdir(os.path.join(bdir, d))])
            for old in olds[:-5]:
                shutil.rmtree(os.path.join(bdir, old), ignore_errors=True)
        except Exception as e:
            print("save backup failed: %s" % e)
PY
fi

# ---- 让出上屏：清理抢占 DRM 的其他应用，并向 banana-ui 声明本游戏进程 ----
# CananaFileManager 的 menu.py 设了 SDL_KMSDRM_REQUIRE_DRM_MASTER=0，即使不是 DRM master
# 也能 set_crtc 覆盖上屏：实测进游戏后上屏变成它的二维码状态页、mkxp-z 退出时报
# ERROR: Could not restore CRTC；若它先占屏，mkxp-z 直接报 Error creating window:
# kmsdrm not available 秒退。只停占屏的 UI/桥接进程，不动 CananaFileManager --daemon 网页服务。
# 2026-12-31 真机修复：本脚本常由 pocketrm-picker.py 作为子进程拉起（货架 1A 直启
# `picker <游戏路径>` 或启动器里选游戏，start_new_session=True）。此前把 picker 一并
# kill 会触发它的 SIGTERM 处理器（_on_sig→killpg）把本脚本反杀——游戏从未启动、
# store-app 状态 0 退出、菜单闪回，表象就是"所有游戏从启动器/货架点进去都闪退"。
# 修复：先收集祖先 PID 链，kill 循环一律跳过祖先（非祖先的残留 picker 仍照杀，
# 其信号处理器会顺带停掉桥接、释放 DRM master，行为不变）。
_anc=" $$"
_a=$$
while :; do
    _pp=$(sed -n 's/^PPid:[[:space:]]*//p' /proc/$_a/status 2>/dev/null)
    case "$_pp" in ""|0|1) break ;; esac
    _anc="$_anc $_pp"
    _a=$_pp
done
for _p in /proc/[0-9]*; do
    [ -r "$_p/cmdline" ] || continue
    _cmd=$(tr '\0' ' ' < "$_p/cmdline" 2>/dev/null) || continue
    case "$_cmd" in
        *cananafilemanager*/menu.py*|*easyrpg-app-bridge*|*pocketrm-picker.py*)
            _pid=${_p##*/}
            [ "$_pid" = "$$" ] && continue
            case "$_anc" in *" $_pid "*) continue ;; esac
            log "释放上屏：停止冲突进程 $_pid (${_cmd:0:120})"
            kill -TERM "$_pid" 2>/dev/null || true
            ;;
    esac
done
sleep 0.3
# ---- 音频独占预检：清理泄漏的 RetroArch/EasyRPG 残留实例 ----
# asound.conf 的 default 播放走 banana_eq → hw:1 直连（无 dmix），独占打开。
# 实测（2026-12-31 真机）：EasyRPG 的 RetroArch 实例退出时进程泄漏（菜单已回、
# banana-ui 认为游戏已结束，但 retroarch 还活着持有 pcmC1D0p），此后 OpenAL
# alcOpenDevice 失败，mkxp-z 按"致命初始化错误"路径 SDL_DestroyWindow+return 0
# （engine/src/main.cpp:662）静默退出，退出码还是 0——表象即所有游戏 3 秒内
# "正常退出"的闪退。本脚本被菜单调起时必然处于无游戏状态，此时任何持有
# /dev/snd/pcm* 的 retroarch 实例都属泄漏：先 TERM，1.5s 不退再 KILL。
for _p in /proc/[0-9]*; do
    [ -r "$_p/cmdline" ] || continue
    _cmd=$(tr '\0' ' ' < "$_p/cmdline" 2>/dev/null) || continue
    case "$_cmd" in *retroarch*) ;; *) continue ;; esac
    _holds=""
    for _fd in "$_p"/fd/*; do
        _t=$(readlink "$_fd" 2>/dev/null) || continue
        case "$_t" in /dev/snd/pcm*) _holds="$_t"; break ;; esac
    done
    [ -z "$_holds" ] && continue
    case "$_anc" in *" ${_p##*/} "*) continue ;; esac
    _pid=${_p##*/}
    log "音频被残留进程占用（$_holds）：清理泄漏的 retroarch $_pid (${_cmd:0:90})"
    kill -TERM "$_pid" 2>/dev/null || true
done
for _i in 1 2 3; do
    _left=""
    for _p in /proc/[0-9]*; do
        [ -r "$_p/cmdline" ] || continue
        _cmd=$(tr '\0' ' ' < "$_p/cmdline" 2>/dev/null) || continue
        case "$_cmd" in *retroarch*) ;; *) continue ;; esac
        _pid=${_p##*/}
        kill -0 "$_pid" 2>/dev/null || continue
        case "$_anc" in *" $_pid "*) continue ;; esac
        for _fd in "$_p"/fd/*; do
            _t=$(readlink "$_fd" 2>/dev/null) || continue
            case "$_t" in /dev/snd/pcm*) _left="$_pid"; break ;; esac
        done
        [ -n "$_left" ] && break
    done
    [ -z "$_left" ] && break
    sleep 0.5
    [ "$_i" = 2 ] && kill -KILL "$_left" 2>/dev/null || true
done
# banana-ui 与 game.pid：实测（2026-12-31 真机）banana-ui 并不因 game.pid 存在而让出
# DRM master——它只在「自己发起启动」时先让出（ui/src/main.cpp 的 launch 流程）。
# 外部（SSH/脚本）想以货架同款方式启动游戏，正确姿势是把游戏路径写进
# /run/banana/launch（main.cpp:4297 "for testing over SSH"），由菜单自己执行 run=，
# 全程 DRM 让渡、会话、退出回菜单都有 banana-ui 管理；本脚本被 banana-ui 调起时
# 写 game.pid 仅用于 banana-ui 判断游戏是否还在跑（gamesync/cover 等用途）。
cleanup_game_pid() {
    [ -f /run/banana/game.pid ] || return 0
    [ "$(cat /run/banana/game.pid 2>/dev/null || true)" = "$$" ] && rm -f /run/banana/game.pid 2>/dev/null || true
}
if [ -d /run/banana ]; then
    _cur=$(cat /run/banana/game.pid 2>/dev/null || true)
    if [ -z "$_cur" ] || ! kill -0 "$_cur" 2>/dev/null; then
        if printf '%s' "$$" > /run/banana/game.pid.new 2>/dev/null; then
            mv -f /run/banana/game.pid.new /run/banana/game.pid 2>/dev/null || true
            log "已向 banana-ui 声明游戏进程 $$（让出上屏 DRM）"
        fi
    fi
fi

# ---- 运行环境 ----
# HOME 固定到存档目录：banana-ui 传下来的 HOME 可能是 / 或未设，导致
# mkxp 把缓存写到 //.cache（只读文件系统）并反复告警
export HOME="$SAVE/home"
mkdir -p "$HOME" 2>/dev/null
export XDG_DATA_HOME="$SAVE/data"
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run}
export SDL_KMSDRM_FIRST=${SDL_KMSDRM_FIRST:-${BANANA_TOP:-DSI-2}}
# 强制 KMSDRM：PocketRM 双屏启动器为了在内存画图把自己的进程 SDL_VIDEODRIVER 设成了 dummy，
# 若被 mkxp-z 子进程继承就会报 "OpenGL support ... (dummy)" 秒退；这里强制指定 kmsdrm，不再回退 dummy。
export SDL_VIDEODRIVER=kmsdrm
export SDL_TOUCH_MOUSE_EVENTS=0

# ---- 手柄映射：对齐 EasyRPG（RetroArch）在 RG DS Plus 上的布局 ----
# 物理 A(右)=确定  B(下)=取消/菜单  Y(左)=冲刺(Shift)  X(上)=附加键  L/R=翻页  十字键=方向
# 系统 SDL 自带的 retrogame_joypad 映射是 a:b0(物理B)/b:b1(物理A)，与键帽相反：
# 实测会导致 物理B=确定、物理A=取消。mkxp-z 按 SDL 逻辑键映射（A→RGSS C 确定、
# B→RGSS B 取消、X→RGSS A 冲刺、Y→RGSS X），所以这里用 SDL_GAMECONTROLLERCONFIG
# 把逻辑 A/B/X/Y 对到物理 b1/b0/b3/b2（Y 给冲刺、X 给附加键，与 EasyRPG 一致）。
# mkxp-z 内置的 gamecontrollerdb 不含 retrogame_joypad，环境变量的映射不会被覆盖。
# 两个 GUID 都写上：本机实测值，以及 BananaOS run-gw/run-pokedaisy 用的同型号值。
# 闲置按键的功能键补齐（SELECT=Ctrl+Shift、START=F8、F=F5）由 gen-keybindings.py
# 生成 keybindings.mkxp<VER> 实现；R2=按住 4x 快进，F+Start=退出由热键守护处理。
export SDL_GAMECONTROLLERCONFIG="19009b4d4b4800000111000000010000,retrogame_joypad,a:b1,b:b0,x:b3,y:b2,back:b8,guide:b10,start:b9,leftshoulder:b4,rightshoulder:b5,lefttrigger:b6,righttrigger:b7,leftstick:b11,rightstick:b12,dpup:b13,dpdown:b14,dpleft:b15,dpright:b16,leftx:a0,lefty:a1,rightx:a2,righty:a3,platform:Linux,
190000004b4800000111000000010000,RetroGame Joypad,a:b1,b:b0,x:b3,y:b2,back:b8,guide:b10,start:b9,leftshoulder:b4,rightshoulder:b5,lefttrigger:b6,righttrigger:b7,leftstick:b11,rightstick:b12,dpup:b13,dpdown:b14,dpleft:b15,dpright:b16,leftx:a0,lefty:a1,rightx:a2,righty:a3,platform:Linux,"
export SDL_AUDIODRIVER=alsa
export SDL_OPENGL_ES_DRIVER=1
export LD_LIBRARY_PATH="$APP/runtime/lib:${LD_LIBRARY_PATH:-}"
export GAMEDIR="$GAME_DIR"
# Win32API INI 读写兜底（000-win32-stub.rb）存到本游戏独立存档目录，避免多游戏共用 runtime/Game.ini
export POCKETRM_SAVE_DIR="$SAVE"
# P0 异常行号打点（026-crash-tracepoint.rb）输出位置，与退出归因统一
export POCKETRM_TRACE_FILE="$SAVE/logs/last-line.txt"
# 缺封面（或只有静态低置信封面 .guess 待升级）时，交给 005-title-cover.rb 在游戏内抓真实标题画面
COVER_ROOT=$DATA/roms/rpgss
case "$ORIG_GAME" in
    /run/sd2/*) COVER_ROOT=/run/sd2/roms/rpgss ;;
esac
COVER_BOX="$COVER_ROOT/media/box"
mkdir -p "$COVER_BOX" 2>/dev/null || true
[ -d "$COVER_BOX" ] || { COVER_BOX=$DATA/roms/rpgss/media/box; mkdir -p "$COVER_BOX" 2>/dev/null || true; }
COVER_DST="$COVER_BOX/$STEM.png"
export POCKETRM_COVER_SNAP=""
if [ ! -f "$COVER_DST" ] || [ -f "$COVER_DST.guess" ]; then
    export POCKETRM_COVER_SNAP="$SAVE/logs/title-cover-snap.png"
    rm -f "$POCKETRM_COVER_SNAP" "$SAVE/logs/.cover-cur.png" "$SAVE/logs/.cover-ref.png" 2>/dev/null || true
fi
# R2 快进状态文件（pocketrm-hotkeys.py 在按住 R2 时写 4、松开写 1，004 补丁读）
FF_STATE=${POCKETRM_FF_FILE:-/tmp/pocketrm-ff}
export POCKETRM_FF_FILE="$FF_STATE"
printf '1' > "$FF_STATE" 2>/dev/null || true
# 摇杆虚拟鼠标状态文件（pocketrm-hotkeys.py 把唯一摇杆 ABS_X/ABS_Y 与 R3/L3 点击
# 原子写成 "enabled x y buttons"，025-virtual-mouse.rb 喂给魔力宝贝的 Win32API 鼠标）
VMOUSE_STATE=${POCKETRM_VMOUSE_STATE:-/tmp/pocketrm-vmouse.$$.state}
export POCKETRM_VMOUSE_STATE="$VMOUSE_STATE"
rm -f "$VMOUSE_STATE" 2>/dev/null || true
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

# ---- 掌机功能键补齐（SELECT=Ctrl+Shift / START=F8 / F=F5）----
# mkxp-z 从 customDataPath=$SAVE/data/PocketRM/$ID 读取 keybindings.mkxp<VER>
# （engine/src/input/keybindings.cpp: loadBindings），覆盖引擎默认绑定。
# 默认手柄绑定不含 Ctrl/Shift/F5..F9，因此用引擎原生二进制键位表把掌机
# 闲置的 SELECT/START/F 映射到魔力宝贝等游戏用到的对话快进、商店快捷成交、
# 自动存档/设置菜单与截图；原有 A/B/X/Y/L/R/十字键映射完全保留。
if [ -f "$APP/bin/gen-keybindings.py" ] && command -v python3 >/dev/null 2>&1; then
    python3 "$APP/bin/gen-keybindings.py" "$SAVE/data/PocketRM/$ID/keybindings.mkxp$VER" "$VER" \
        && log "已生成掌机键位表 keybindings.mkxp$VER" \
        || log "警告: 生成键位表失败，沿用引擎默认键位"
fi

# ---- 启动引擎（后台），并挂上 F + Start 强制退出 ----
# 不用系统的 gw-hotkeys：它是 Game&Watch 专用版 MAME 的热键工具，
# 单按 F 松开会发 SIGUSR1、单按 L2 会发 SIGUSR2，mkxp-z 未捕获这两个信号会直接被杀（rc=138/140）。
# 改用 PocketRM 自研 pocketrm-hotkeys.py：只在 F + Start 同时按住时发 SIGTERM，
# 单按 F、单按 L2 等所有其他按键一律不发信号；另由 --ff-file 把按住 R2 写成 4x 倍率给 004 补丁读取，交给游戏自己响应。
# 双保险：子 shell 里忽略 SIGUSR1/SIGUSR2 再 exec mkxp-z（exec 保留 SIG_IGN 属性），
# 防止任何外部守护误发 USR1/USR2 把引擎打死。
# 菜单关闭游戏时会 TERM 本脚本，这里转给引擎（run-gw / run-retroarch 同款做法）。
QUIT_MARK="$RUN/.hotkey-quit"
rm -f "$QUIT_MARK"
# ---- DRM 让渡竞态防护（P1）----
# 根因（真机 2026-12-31 定位）：SDL2 的 KMSDRM 在 REQURE_DRM_MASTER 默认开时，
# 对每个连接器做 SET_MASTER + drmAuthMagic 自检，banana-ui 持有 master 时
# AuthMagic 返回 -EACCES，引擎即报 "Error creating window: kmsdrm not available"。
# 货架路径无此问题：banana-ui 自己发起启动前会让出 master（实测 743ms）。
# 从 SSH 直调本脚本时 banana-ui 仍持有 master，引擎必然失败——外部启动请改走
# /run/banana/launch（见上方说明）。此处保留双保险兜底非货架入口的偶发窗口：
# ① 启动前探测 card0 能否成为 DRM master（最多等 20s）；
# ② 引擎若死于建窗错误且还有重试额度，自动重拉。
if command -v python3 >/dev/null 2>&1 && [ -e /dev/dri/card0 ]; then
    _drm_ok=0; _drm_waited=0
    while [ "$_drm_waited" -lt 20 ]; do
        if python3 -c '
import fcntl, os
fd = os.open("/dev/dri/card0", os.O_RDWR)
try:
    fcntl.ioctl(fd, 0x6401)  # DRM_IOCTL_SET_MASTER：被其他进程占用时失败
finally:
    os.close(fd)             # 关闭 fd 释放探测期间短暂持有的 master
' 2>/dev/null; then
            _drm_ok=1
            log "DRM master 空闲（等待 ${_drm_waited}s）"
            break
        fi
        sleep 1
        _drm_waited=$((_drm_waited+1))
    done
    [ "$_drm_ok" = 0 ] && log "警告: DRM master 20s 未释放，仍尝试启动"
fi
run_engine_once() {
    (
        trap '' USR1 USR2
        exec "$BIN" >"$SESS" 2>&1
    ) &
    GPID=$!
    trap 'kill -TERM "$GPID" 2>/dev/null; cleanup_game_pid' TERM INT HUP
    HOTKEY=""
    if [ -f "$APP/bin/pocketrm-hotkeys.py" ]; then
        python3 "$APP/bin/pocketrm-hotkeys.py" "$GPID" --marker "$QUIT_MARK" --ff-file "$FF_STATE" \
            --vmouse-state "$VMOUSE_STATE" >>"$LOG" 2>&1 &
        HOTKEY=$!
    fi
    # P0 观测：每 5 秒采样 VmRSS/Shmem/SUnreclaim/MemAvailable，并留存 maps 供 rc=139 归因
    MEMWATCH=""
    if [ -f "$APP/bin/pocketrm-memwatch.py" ]; then
        python3 "$APP/bin/pocketrm-memwatch.py" "$GPID" "$SAVE/logs/mem.csv" \
            --maps "$SAVE/logs/maps.txt" >/dev/null 2>&1 &
        MEMWATCH=$!
    fi
    wait "$GPID"
    RC=$?
    while kill -0 "$GPID" 2>/dev/null; do
        wait "$GPID"; W=$?; [ "$W" = 127 ] && break; RC=$W
    done
    [ -n "$HOTKEY" ] && kill "$HOTKEY" 2>/dev/null
    [ -n "$HOTKEY" ] && wait "$HOTKEY" 2>/dev/null
    [ -n "$MEMWATCH" ] && kill "$MEMWATCH" 2>/dev/null
    [ -n "$MEMWATCH" ] && wait "$MEMWATCH" 2>/dev/null
}
RC=0; ENGINE_TRY=0
while [ "$ENGINE_TRY" -lt 3 ]; do
    ENGINE_TRY=$((ENGINE_TRY+1))
    run_engine_once
    # 注意：mkxp-z 建窗失败时进程退出码可能是 0（见下方致命错误检测注释），
    # 不能用 RC 判断重试，必须直接查 session.log 的建窗错误特征
    if [ "$ENGINE_TRY" -lt 3 ] && grep -q 'Error creating window' "$SESS" 2>/dev/null; then
        log "建窗失败（banana-ui DRM 让渡竞态），2s 后自动重试（$ENGINE_TRY/3）"
        sleep 2
        continue
    fi
    break
done
rm -f "$FF_STATE" "$VMOUSE_STATE" 2>/dev/null || true
# 游戏内实机抓到了真实标题画面 → 退出后合成标准 320×448 封面（不受本次运行成败影响）
if [ -n "${POCKETRM_COVER_SNAP:-}" ] && [ -s "$POCKETRM_COVER_SNAP" ]; then
    if python3 "$APP/bin/auto-cover.py" --compose-snap "$POCKETRM_COVER_SNAP" "$COVER_DST" >/dev/null 2>&1; then
        log "封面: 已由游戏内标题画面生成 $COVER_DST"
    else
        log "封面: 游戏内截图合成封面失败"
    fi
fi
rm -f "${POCKETRM_COVER_SNAP:-/nonexistent}" "$SAVE/logs/.cover-cur.png" "$SAVE/logs/.cover-ref.png" 2>/dev/null || true
DUR=$(( $(date +%s) - START_TS ))
if [ -f "$QUIT_MARK" ]; then
    # F+Start 主动退出属于正常收尾，归一化为 0，不写 game_crash，上层不弹崩溃提示
    KIND="信号收尾（F+Start 热键退出）"
    RC=0
    rm -f "$QUIT_MARK"
else
    # mkxp-z 遇到未捕获 Ruby 异常或建窗失败（OpenGL/dummy）时进程退出码仍可能是 0，
    # 不能只看 RC 就标「正常退出」：检查 session.log 里的明确致命特征并改成非零退出 + game_crash。
    # P0：异常退出时抓内核 OOM / Panfrost 现场；exec 后引擎沿用 GPID，可精确匹配
    DMESG_FILE="$SAVE/logs/dmesg-oom.txt"
    rm -f "$DMESG_FILE" 2>/dev/null || true
    if [ "$RC" -ne 0 ]; then
        dmesg 2>/dev/null | grep -iE 'Out of memory|Killed process|oom-kill|panfrost.*(fault|timeout|mmu_map)' | tail -n 20 > "$DMESG_FILE" 2>/dev/null || true
    fi
    TRACE_FILE="${POCKETRM_TRACE_FILE:-$SAVE/logs/last-line.txt}"
    FATAL_RE='Error creating window|Error creating renderer|\((NoMethodError|RGSSError|LoadError|RuntimeError|ArgumentError|TypeError|NameError|ZeroDivisionError|SyntaxError|IndexError|IOError|NotImplementedError|SecurityError|RangeError|RegexpError|EncodingError|SystemCallError|FrozenError|NoMatchingPatternError)\)|\(Errno::[A-Za-z0-9]+\)'
    if [ -f "$SESS" ] && grep -Eq "$FATAL_RE" "$SESS" 2>/dev/null; then
        FIRST_ERR=$(grep -E -m1 "$FATAL_RE" "$SESS" 2>/dev/null | tr -d '\r\n' | cut -c1-180)
        # 缺 RTP 的游戏典型表现为素材 ENOENT：给用户「启动器内安装」的可执行提示
        if [ -z "$RTP_FOUND" ] && [ "$VER" -ge 1 ] && printf '%s' "$FIRST_ERR" | grep -q "Errno::ENOENT"; then
            FIRST_ERR="缺少RTP素材,启动器设置内可在线安装 | $(printf '%s' "$FIRST_ERR" | cut -c1-120)"
        fi
        printf '%s\n' "$FIRST_ERR" > "$SAVE/logs/last-error.txt" 2>/dev/null || true
        RC=1
        KIND="启动失败（脚本或显示异常，详见 session.log）"
        log "检测到引擎致命错误: $FIRST_ERR"
        printf 'game_crash\nreason=%s\nrc=%s\n' "$FIRST_ERR" "$RC" > "$STATUS_FILE" 2>/dev/null || true
    else
        case "$RC" in
            0)        KIND="正常退出" ;;
            137)
                      # 137 不再一律当成菜单关闭：dmesg 若记录 Killed process <GPID> 即为 OOM
                      KIND="信号收尾（菜单关闭）"
                      if [ -s "$DMESG_FILE" ] && grep -q "Killed process $GPID" "$DMESG_FILE" 2>/dev/null; then
                          KIND="内核 OOM 杀死（Panfrost/GPU 显存不足，详见 dmesg-oom.txt）"
                          printf 'game_crash\nreason=kernel OOM (Killed process %s)\nrc=%s\n' "$GPID" "$RC" > "$STATUS_FILE" 2>/dev/null || true
                      fi
                      ;;
            139)      KIND="异常退出（SIGSEGV 原生崩溃，详见 maps.txt 与 session.log）" ;;
            138|140)  KIND="异常退出（外部误发 SIGUSR1/SIGUSR2）" ;;
            9)        KIND="内核 OOM 杀死（SIGKILL）" ;;
            143)      KIND="信号收尾（菜单关闭）" ;;
            *)
                      KIND="异常退出"
                      REASON=$(tail -n 15 "$SESS" 2>/dev/null | tr -d '\r' | grep -v '^[[:space:]]*$' | tail -n 1 | cut -c1-180)
                      printf '%s\n' "$REASON" > "$SAVE/logs/last-error.txt" 2>/dev/null || true
                      printf 'game_crash\nreason=%s\nrc=%s\n' "$REASON" "$RC" > "$STATUS_FILE" 2>/dev/null || true
                      ;;
        esac
    fi
    case "$RC" in
        9|138|139|140)
            REASON=$(tail -n 15 "$SESS" 2>/dev/null | tr -d '\r' | grep -v '^[[:space:]]*$' | tail -n 1 | cut -c1-180)
            printf 'game_crash\nreason=%s\nrc=%s\n' "$REASON" "$RC" > "$STATUS_FILE" 2>/dev/null || true
            ;;
    esac
    if [ "$RC" -ne 0 ] && [ -s "$TRACE_FILE" ]; then
        log "最后异常位置: $(tail -n 3 "$TRACE_FILE" | tr '\n' ' ' | cut -c1-300)"
    fi
fi
log "退出码 $RC（$KIND），运行 ${DUR}s"
if [ -s "$SAVE/logs/mem.csv" ]; then
    awk -F, 'NR>1 {if($2+0>mr)mr=$2+0; if($6+0>ms)ms=$6+0; if($9+0<ma||ma==0)ma=$9+0} END {printf "memory peak: VmRSS=%d MB, Shmem=%d MB, min MemAvailable=%d MB\n", mr/1024, ms/1024, ma/1024}' \
        "$SAVE/logs/mem.csv" >>"$LOG" 2>/dev/null || true
fi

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
if [ "$RC" -ne 0 ] && [ "$RC" -ne 137 ] && [ "$RC" -ne 143 ] && [ ! -s "$STATUS_FILE" ]; then
    printf 'game_crash\nrc=%s\n' "$RC" > "$STATUS_FILE" 2>/dev/null
fi
cleanup_game_pid
exit "$RC"
