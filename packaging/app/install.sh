#!/bin/bash
# 幂等注册：系统段 + 主题图标 + 游戏/RTP 目录。
# 应用文件本身由安装包解压就位；本脚本只负责把 PocketRM 接入 BananaOS 货架。
set -eu

DATA=${DATA:-/data}
APP=$DATA/store/apps/pocketrm
SYS=$DATA/banana/systems.conf
SETCONF=$DATA/banana/settings.conf

PY=python3
command -v python3 >/dev/null 2>&1 || PY=python
[ -f "$APP/bin/merge-systems.py" ] || {
    echo "缺少 $APP/bin/merge-systems.py（请用完整安装包）" >&2
    exit 1
}

mkdir -p "$(dirname "$SYS")"

# 兜底补执行位（解压链路若未保留 POSIX 权限也能跑）。
chmod +x "$APP/"*.sh "$APP/bin/"*.py "$APP/bin/pkm-bridge-wrap" "$APP/runtime/mkxp-z" \
         "$DATA/store/tiles/PocketRM.sh" 2>/dev/null || true

# 首次运行备份一次用户 systems.conf（之后升级不再覆盖原备份）。
touch "$SYS"
if [ ! -f "$SYS.before-pocketrm" ]; then
    cp -f "$SYS" "$SYS.before-pocketrm"
fi

# 替换/插入 [rpgss] 段，段外内容逐字节保留。
"$PY" "$APP/bin/merge-systems.py" "$SYS" --install

# 把系统图标映射到当前主题（无可视化 json 的内置主题则生成用户主题）。
if [ -f "$APP/bin/shelf-icon.py" ] && command -v "$PY" >/dev/null 2>&1; then
    "$PY" "$APP/bin/shelf-icon.py" install "$SETCONF" "$DATA/banana/themes" || true
fi

# 两卡的游戏目录与 RTP 素材目录。
for base in "$DATA/roms" /run/sd2/roms; do
    [ -d "$base" ] || continue
    mkdir -p "$base/rpgss/_rtp/XP" "$base/rpgss/_rtp/VX" "$base/rpgss/_rtp/VXAce" 2>/dev/null || continue
    d="$base/rpgss"
    fd="$d/fonts"
    if mkdir -p "$fd" 2>/dev/null; then
        [ -f "$fd/放字体说明-README.txt" ] || cat > "$fd/放字体说明-README.txt" <<'FEOF'
把 .ttf / .otf 字体文件复制到本目录，打开 PocketRM 启动器设置页会自动扫描，
或点「扫描新字体」立即识别，再在「启动器字体」一项切换即可（只影响启动器，不影响游戏字体）。

Drop .ttf / .otf font files here. Open PocketRM Settings (or press A on Scan Fonts)
to detect them, then pick one under Launcher Font. Only affects the launcher UI.
FEOF
    fi
    [ -f "$d/README.txt" ] || cat > "$d/README.txt" <<'EOF'
把 RPG Maker XP / VX / VX Ace 的游戏文件夹（含 Game.ini / Game.rgss3a / Game.rgssad / Game.exe）
整个放进本目录，或打包成 .zip 放进来。游戏会出现在主菜单的 RPG Maker 货架里，选中即运行。
文件夹游戏不用改名、不用压缩：PocketRM 会自动在旁边生成一个同名的 .rgssdir 占位文件
（内容是该文件夹的相对路径），只要看到它就能在货架里看到游戏；删文件夹时把占位文件一起删掉即可。

Put your RPG Maker XP/VX/VX Ace game folders (Game.ini / Game.rgss3a / Game.rgssad / Game.exe)
here, or drop a .zip pack. Games show up in the RPG Maker shelf on the main menu.
Folder games need no renaming or zipping: a <name>.rgssdir pointer is created automatically.
EOF
done

# 清理 v0.1.1 遗留的 Ports 快捷方式（本版本不再走 Ports 菜单）。
rm -f "$DATA/roms/ports/PocketRM.sh" /run/sd2/roms/ports/PocketRM.sh 2>/dev/null || true

# 让前端重建合并后的系统列表。
if [ -f /run/banana/systems.conf ] && [ -x /usr/libexec/banana/systems-merge ]; then
    /usr/libexec/banana/systems-merge >/dev/null 2>&1 || true
fi
sync
exit 0
