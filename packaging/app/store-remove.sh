#!/bin/bash
# BananaOS Store pre_remove hook (rocknixds-store "pre_remove").
# Undo the native-shelf registration, but leave the app folder itself in place:
# the Store removes it afterwards and keeps the files its "keep" list names.
# Games, covers, saves and settings under roms/rpgss are deliberately untouched.
set -u

DATA=${DATA:-/data}
APP=$DATA/store/apps/pocketrm
SYS=$DATA/banana/systems.conf
SETCONF=$DATA/banana/settings.conf

PY=python3
command -v python3 >/dev/null 2>&1 || PY=python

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


if [ -f "$SYS" ] && [ -f "$APP/bin/merge-systems.py" ] && command -v "$PY" >/dev/null 2>&1; then
    "$PY" "$APP/bin/merge-systems.py" "$SYS" --remove >/dev/null 2>&1 || true
fi
if [ -f "$APP/bin/shelf-icon.py" ] && command -v "$PY" >/dev/null 2>&1; then
    "$PY" "$APP/bin/shelf-icon.py" uninstall "$SETCONF" "$DATA/banana/themes" >/dev/null 2>&1 || true
fi

# Clean up v0.1.1 legacy Ports shortcuts (this version no longer uses the Ports menu).
rm -f "$DATA/roms/ports/PocketRM.sh" /run/sd2/roms/ports/PocketRM.sh 2>/dev/null || true

# Ask the running frontend to rebuild its merged system list.
if [ -f /run/banana/systems.conf ] && [ -x /usr/libexec/banana/systems-merge ]; then
    /usr/libexec/banana/systems-merge >/dev/null 2>&1 || true
fi
sync
exit 0