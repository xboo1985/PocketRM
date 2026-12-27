#!/bin/bash
# PocketRM 商店磁贴入口：幂等确保注册，然后打开应用入口。
# 主入口是主菜单货架里的 RPG Maker（rpgss）行；本磁贴负责安装/补注册与补封面。
set -u

DATA=${DATA:-/data}
APP=$DATA/store/apps/pocketrm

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
    if [ -f /run/banana/pocketrm-app-bridge.pid ]; then
        BP=$(cat /run/banana/pocketrm-app-bridge.pid 2>/dev/null)
        if [ -n "$BP" ] && kill -0 "$BP" 2>/dev/null; then
            kill -TERM "$BP" 2>/dev/null
            sleep 1
            kill -KILL "$BP" 2>/dev/null
        fi
    fi
    rm -f /run/banana/pocketrm-app-bridge.pid /dev/shm/easyrpg-app-top /dev/shm/easyrpg-app-bottom
    exit $RC
fi
exit 0
