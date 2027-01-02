#!/bin/bash
# PocketRM 商店磁贴入口：幂等确保注册，然后打开应用入口。
# 主入口是主菜单货架里的 RPG Maker（rpgss）行；本磁贴负责安装/补注册与补封面。
set -u

DATA=${DATA:-/data}
APP=$DATA/store/apps/pocketrm

_is_bridge_pid() {
    local _p=$1 _c
    case "$_p" in ''|*[!0-9]*) return 1 ;; esac
    [ -r "/proc/$_p/cmdline" ] || return 1
    _c=$(tr '\0' ' ' < "/proc/$_p/cmdline" 2>/dev/null) || return 1
    case "$_c" in *easyrpg-app-bridge*|*mock_bridge*) return 0 ;; esac
    return 1
}

_picker_running() {
    for _d in /proc/[0-9]*; do
        [ "$_d" = "/proc/$$" ] && continue
        [ -r "$_d/cmdline" ] || continue
        _c=$(tr '\0' ' ' < "$_d/cmdline" 2>/dev/null) || continue
        case "$_c" in *pocketrm-picker.py*) return 0 ;; esac
    done
    return 1
}

# 启动前清理上一次异常残留的孤儿桥（仅清理已被 init 收养的 PPid=1 桥，且无活跃 picker 时），
# 避免旧桥占着 DRM master 导致新启动器/菜单黑屏。
if ! _picker_running; then
    _orphan=0
    for _d in /proc/[0-9]*; do
        _bp=${_d#/proc/}
        _is_bridge_pid "$_bp" || continue
        _pp=$(sed -n 's/^PPid:[[:space:]]*//p' "$_d/status" 2>/dev/null)
        if [ "$_pp" = "1" ]; then
            kill -TERM "$_bp" 2>/dev/null || true
            _orphan=1
        fi
    done
    if [ "$_orphan" = "1" ]; then
        sleep 0.5
        for _d in /proc/[0-9]*; do
            _bp=${_d#/proc/}
            _is_bridge_pid "$_bp" || continue
            _pp=$(sed -n 's/^PPid:[[:space:]]*//p' "$_d/status" 2>/dev/null)
            _st=$(sed -n 's/^State:[[:space:]]*\(\.\).*/\1/p' "$_d/status" 2>/dev/null)
            if [ "$_pp" = "1" ] && [ "$_st" != "Z" ]; then
                kill -KILL "$_bp" 2>/dev/null || true
            fi
        done
    fi
fi

# 缺运行时或系统段未注册时补跑安装；已就位则跳过，省每次打开的时间。
if [ ! -x "$APP/runtime/mkxp-z" ] || \
   ! grep -q '^\[rpgss\]' "$DATA/banana/systems.conf" 2>/dev/null; then
    [ -f "$APP/install.sh" ] && bash "$APP/install.sh" >/dev/null 2>&1
fi

# 后台补一次自动封面（幂等、锁目录、timeout、丢弃输出，不阻塞）。
if [ -f "$APP/bin/auto-cover.py" ] && mkdir /tmp/pocketrm-autocover.lock 2>/dev/null; then
    setsid sh -c 'timeout 90 python3 /data/store/apps/pocketrm/bin/auto-cover.py >/dev/null 2>&1; rmdir /tmp/pocketrm-autocover.lock 2>/dev/null' >/dev/null 2>&1 &
fi

# 商店磁贴/入口打开双屏启动器；系统货架点具体游戏则走 launch-game.sh 直启（1A）。
# 不 exec：picker 退出后兜底清理可能残留的桥接进程与 SHM，防止孤儿桥接占死 DRM 造成黑屏。
if [ -x "$APP/bin/pocketrm-picker.py" ]; then
    python3 "$APP/bin/pocketrm-picker.py" "$@"
    RC=$?
    BP=$(cat /run/banana/pocketrm-app-bridge.pid 2>/dev/null || true)
    if _is_bridge_pid "$BP"; then
        _pids="$BP"
        for _d in /proc/[0-9]*; do
            _pp=$(sed -n 's/^PPid:[[:space:]]*//p' "$_d/status" 2>/dev/null)
            [ "$_pp" = "$BP" ] && _pids="$_pids ${_d#/proc/}"
        done
        for _p in $_pids; do kill -TERM "$_p" 2>/dev/null || true; done
        _i=0
        while [ $_i -lt 15 ]; do
            _alive=0
            for _p in $_pids; do
                if _is_bridge_pid "$_p"; then
                    _st=$(sed -n 's/^State:[[:space:]]*\(\.\).*/\1/p' "/proc/$_p/status" 2>/dev/null)
                    [ "$_st" != "Z" ] && _alive=1
                fi
            done
            [ "$_alive" = "0" ] && break
            sleep 0.1
            _i=$((_i+1))
        done
        for _p in $_pids; do
            if _is_bridge_pid "$_p"; then
                _st=$(sed -n 's/^State:[[:space:]]*\(\.\).*/\1/p' "/proc/$_p/status" 2>/dev/null)
                [ "$_st" != "Z" ] && kill -KILL "$_p" 2>/dev/null || true
            fi
        done
    fi
    rm -f /run/banana/pocketrm-app-bridge.pid /dev/shm/easyrpg-app-top /dev/shm/easyrpg-app-bottom
    sleep 0.2
    exit $RC
fi
exit 0
