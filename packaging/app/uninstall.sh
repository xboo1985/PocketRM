#!/bin/bash
# 移除 PocketRM 集成。游戏、封面、缓存、存档全部保留。
set -u

DATA=${DATA:-/data}
APP=$DATA/store/apps/pocketrm
SYS=$DATA/banana/systems.conf
SETCONF=$DATA/banana/settings.conf
TILE=$DATA/store/tiles/PocketRM.sh
LOG=$DATA/roms/rpgss/.pocketrm-install.log

PY=python3
command -v python3 >/dev/null 2>&1 || PY=python

say() {
    printf '%s\n' "$*"
    mkdir -p "$(dirname "$LOG")" 2>/dev/null
    printf '%s\n' "$*" >>"$LOG" 2>/dev/null || true
}

say "卸载 PocketRM（保留 roms/rpgss 游戏、封面与存档）"

# 0) 先停掉仍在后台残留的 PocketRM 进程与桥接，避免删文件后孤儿桥继续推黑帧占住双屏 DRM
for _d in /proc/[0-9]*; do
    [ -r "$_d/cmdline" ] || continue
    _cmd=$(tr '\0' ' ' < "$_d/cmdline" 2>/dev/null) || continue
    _pid=${_d#/proc/}
    case "$_cmd" in *pocketrm-picker.py*|*apps/pocketrm/launch.sh*)
        [ "$_pid" = "$$" ] && continue
        kill -TERM "$_pid" 2>/dev/null || true
        ;;
esac
done
sleep 0.5
_BP=$(cat /run/banana/pocketrm-app-bridge.pid 2>/dev/null || true)
for _d in /proc/[0-9]*; do
    [ -r "$_d/cmdline" ] || continue
    _cmd=$(tr '\0' ' ' < "$_d/cmdline" 2>/dev/null) || continue
    _pid=${_d#/proc/}
    case "$_cmd" in *easyrpg-app-bridge*) ;; *) continue ;; esac
    _pp=$(sed -n 's/^PPid:[[:space:]]*//p' "$_d/status" 2>/dev/null)
    if [ "$_pid" = "$_BP" ] || [ "$_pp" = "1" ]; then
        kill -KILL "$_pid" 2>/dev/null || true
    fi
done
rm -f /run/banana/pocketrm-app-bridge.pid /dev/shm/easyrpg-app-top /dev/shm/easyrpg-app-bottom 2>/dev/null || true


# 1) 移除 [rpgss] 段
if [ -f "$SYS" ] && [ -f "$APP/bin/merge-systems.py" ] && command -v "$PY" >/dev/null 2>&1; then
    res=$("$PY" "$APP/bin/merge-systems.py" "$SYS" --remove 2>/dev/null || echo failed)
    say "   [rpgss] → $res"
fi

# 2) 还原主题图标映射
if [ -f "$APP/bin/shelf-icon.py" ] && command -v "$PY" >/dev/null 2>&1; then
    "$PY" "$APP/bin/shelf-icon.py" uninstall "$SETCONF" "$DATA/banana/themes" || true
fi

# 3) 清理 v0.1.1 遗留 Ports 快捷方式
rm -f "$DATA/roms/ports/PocketRM.sh" /run/sd2/roms/ports/PocketRM.sh 2>/dev/null || true

# 4) 删除磁贴与应用本体（游戏/缓存/存档不动）
rm -f "$TILE" \
    "$DATA/store/tiles/media/box/PocketRM.png" \
    "$DATA/store/tiles/media/label/PocketRM.png" 2>/dev/null || true
rm -rf "$APP"

if [ -f /run/banana/systems.conf ] && [ -x /usr/libexec/banana/systems-merge ]; then
    /usr/libexec/banana/systems-merge >/dev/null 2>&1 || true
fi
sync
say "卸载完成；重启一次菜单生效，游戏与存档保留。"
