#!/bin/sh
# 构建 PocketRM v0.2 商店应用 ZIP（store 形态：apps/ + tiles/ 直接解压到 /data/store）。
#
# 用法:
#   sh packaging/build-package.sh [runtime-dir]
# 环境变量:
#   POCKETRM_RUNTIME_DIR   含 mkxp-z 与 lib/ 的预编译运行时目录（优先）
#   POCKETRM_RUNTIME_ZIP   v0.1.1 风格端口包 ZIP，从 PocketRM/runtime/ 抽取
#
# 产物: dist/PocketRM-v<VER>-BananaOS-aarch64.zip
set -eu

ROOT=$(cd "$(dirname "$0")/.." && pwd)
VER=$(tr -d ' \r\n' < "$ROOT/VERSION")
[ -n "$VER" ] || { echo "empty VERSION at $ROOT/VERSION" >&2; exit 1; }
case "$VER" in
    *[!0-9.]*) echo "suspicious VERSION: '$VER'" >&2; exit 1 ;;
esac

RUNTIME_DIR=${1:-${POCKETRM_RUNTIME_DIR:-}}
RUNTIME_ZIP=${POCKETRM_RUNTIME_ZIP:-}

OUT=$ROOT/dist/PocketRM-v$VER-BananaOS-aarch64.zip
STAGE=$(mktemp -d)
trap 'rm -rf "$STAGE"' EXIT INT TERM

APP_STAGE=$STAGE/apps/pocketrm
mkdir -p "$APP_STAGE/bin" "$APP_STAGE/patches" "$APP_STAGE/assets" "$APP_STAGE/images" \
         "$APP_STAGE/runtime/lib" "$STAGE/tiles/media/box" "$STAGE/tiles/media/label"

# --- 应用脚本与资产 ---
# 清掉语法校验/编译留下的 Python 缓存，避免目录被 cp 当成普通文件
rm -rf "$ROOT/packaging/app/bin/__pycache__"
cp "$ROOT/packaging/app/"*.sh "$APP_STAGE/"
cp "$ROOT/packaging/app/"*.txt "$APP_STAGE/" 2>/dev/null || true
find "$ROOT/packaging/app/bin" -maxdepth 1 -type f -exec cp {} "$APP_STAGE/bin/" \;
for p in "$ROOT/packaging/app/patches/"*; do
    case "$(basename "$p")" in *.bak*) continue ;; esac
    cp "$p" "$APP_STAGE/patches/"
done
find "$ROOT/packaging/app/assets" -maxdepth 1 -type f -exec cp {} "$APP_STAGE/assets/" \;
if [ -d "$ROOT/packaging/app/fonts" ]; then
    mkdir -p "$APP_STAGE/fonts"
    find "$ROOT/packaging/app/fonts" -maxdepth 1 -type f -exec cp {} "$APP_STAGE/fonts/" \;
fi
cp "$ROOT/LICENSE-PocketRM.md" "$APP_STAGE/assets/" 2>/dev/null || true
cp "$ROOT/THIRD_PARTY_NOTICES.md" "$APP_STAGE/assets/" 2>/dev/null || true
cp "$ROOT/packaging/tiles/PocketRM.sh" "$STAGE/tiles/PocketRM.sh"
cp "$ROOT/packaging/install-package.sh" "$STAGE/install.sh"

# --- 图标 ---
ICON=$ROOT/porting/images/PocketRM.png
[ -f "$ICON" ] || ICON=$ROOT/packaging/icon.png
[ -f "$ICON" ] || { echo "icon not found: $ICON" >&2; exit 1; }
cp "$ICON" "$APP_STAGE/assets/icon.png"
# Store catalog 读取应用包内 menu.media.image = images/icon.png（与 easyrpg 契约一致）
cp "$ICON" "$APP_STAGE/images/icon.png"
cp "$ICON" "$STAGE/tiles/media/box/PocketRM.png"
cp "$ICON" "$STAGE/tiles/media/label/PocketRM.png"

# --- 运行时（mkxp-z + 私有 .so）---
if [ -n "$RUNTIME_DIR" ]; then
    [ -f "$RUNTIME_DIR/mkxp-z" ] || { echo "runtime dir missing mkxp-z: $RUNTIME_DIR" >&2; exit 1; }
    cp "$RUNTIME_DIR/mkxp-z" "$APP_STAGE/runtime/mkxp-z"
    if [ -d "$RUNTIME_DIR/lib" ]; then
        cp "$RUNTIME_DIR/lib/"* "$APP_STAGE/runtime/lib/" 2>/dev/null || true
    fi
elif [ -n "$RUNTIME_ZIP" ]; then
    command -v unzip >/dev/null 2>&1 || { echo "need unzip to extract $RUNTIME_ZIP" >&2; exit 1; }
    TMPR=$(mktemp -d)
    unzip -q "$RUNTIME_ZIP" "PocketRM/runtime/*" -d "$TMPR"
    [ -f "$TMPR/PocketRM/runtime/mkxp-z" ] || { echo "zip missing runtime/mkxp-z" >&2; rm -rf "$TMPR"; exit 1; }
    cp "$TMPR/PocketRM/runtime/mkxp-z" "$APP_STAGE/runtime/mkxp-z"
    cp "$TMPR/PocketRM/runtime/lib/"* "$APP_STAGE/runtime/lib/" 2>/dev/null || true
    rm -rf "$TMPR"
else
    echo "未提供运行时：设 POCKETRM_RUNTIME_DIR（含 mkxp-z/lib）或 POCKETRM_RUNTIME_ZIP" >&2
    exit 1
fi

# --- 运行时私有库强校验：禁止空 lib/ 静默出包（v0.3.4 漏 11 个 .so 导致游戏起不来/黑屏重试）---
LIB_COUNT=$(find "$APP_STAGE/runtime/lib" -maxdepth 1 -type f -name '*.so*' | wc -l)
if [ "${LIB_COUNT:-0}" -lt 1 ]; then
    echo "错误：$APP_STAGE/runtime/lib 下没有任何私有 .so 库，拒绝生成缺库安装包。" >&2
    echo "请检查 POCKETRM_RUNTIME_DIR/lib 或运行时 ZIP 是否包含完整 11 个私有 .so（见 BUILD.md）。" >&2
    exit 1
fi

# --- 版本号与可执行位 ---
printf '%s\n' "$VER" > "$APP_STAGE/VERSION"
chmod +x "$APP_STAGE/"*.sh "$APP_STAGE/bin/"*.py "$APP_STAGE/bin/pkm-bridge-wrap" "$APP_STAGE/runtime/mkxp-z" "$STAGE/tiles/PocketRM.sh" 2>/dev/null || true
chmod +x "$APP_STAGE/runtime/lib/"* 2>/dev/null || true

# 清理缓存与临时文件
python3 -I -c "import os,shutil,sys; app=sys.argv[1]; [shutil.rmtree(os.path.join(app,d),ignore_errors=True) for d in ('__pycache__',os.path.join('bin','__pycache__'))]" "$APP_STAGE"

# --- 打 ZIP ---
mkdir -p "$ROOT/dist"
python3 -I -c "
import os, sys, zipfile
stage, out = sys.argv[1], sys.argv[2]
with zipfile.ZipFile(out, 'w', zipfile.ZIP_DEFLATED) as z:
    for root, dirs, files in os.walk(stage):
        for f in files:
            p = os.path.join(root, f)
            z.write(p, os.path.relpath(p, stage))
with zipfile.ZipFile(out) as z:
    names = z.namelist()
    libs = [n for n in names if n.startswith('apps/pocketrm/runtime/lib/') and '.so' in n]
    if 'apps/pocketrm/runtime/mkxp-z' not in names or not libs:
        raise SystemExit('post-build check failed: runtime/lib libraries missing from zip')
print('built', out, 'with', len(libs), 'private runtime libs')
" "$STAGE" "$OUT"

# --- 校验和 ---
( cd "$ROOT/dist" && sha256sum "$(basename "$OUT")" > "PocketRM-v$VER-SHA256SUMS.txt" )
ls -lh "$OUT"
