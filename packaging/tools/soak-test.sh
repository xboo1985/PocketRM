#!/usr/bin/env bash
# PocketRM 无人值守稳定性压测器（在掌机 / QEMU guest 上运行）
#
# 用法：soak-test.sh [ROUNDS] [STAY_SECONDS] [GAME_ZIP]
#   默认 3 局、每局 90 秒；GAME_ZIP 缺省读 /run/banana/launch 第一行。
# 每局：启动 -> 停留 -> TERM 收尾 -> 记录退出码、内存峰值、异常打点、OOM 快照。
# 汇总写入 $SAVE/logs/soak-summary.txt。不修改 /run/banana/launch，不抢 UI。

set -u
APP=/data/store/apps/pocketrm
ROUNDS=${1:-3}
STAY=${2:-90}
GAME=${3:-$(head -n 1 /run/banana/launch 2>/dev/null)}
if [ -z "$GAME" ] || [ ! -f "$GAME" ]; then
    echo "soak-test: game zip not found: $GAME" >&2
    exit 2
fi
if pgrep -f '/runtime/mkxp-z' >/dev/null 2>&1; then
    echo "soak-test: mkxp-z already running, stop it first" >&2
    exit 3
fi

ID=$(basename "$GAME" .zip)
# 存档根与 launch-game.sh 保持一致：游戏在 sd2 卡则存 sd2，否则存 /data 卡
case "$GAME" in
    /run/sd2/*) SAVE_ROOT=/run/sd2/roms/savestates/rpgss ;;
    *)          SAVE_ROOT=/data/roms/savestates/rpgss ;;
esac
[ -d "$(dirname "$SAVE_ROOT")" ] || SAVE_ROOT=/data/roms/savestates/rpgss
SAVE="$SAVE_ROOT/$ID"
SUMMARY="$SAVE/logs/soak-summary.txt"
mkdir -p "$SAVE/logs"
: > "$SUMMARY"

printf 'soak-test start %s | rounds=%s stay=%ss game=%s\n' "$(date '+%F %T')" "$ROUNDS" "$STAY" "$GAME" | tee -a "$SUMMARY"

for r in $(seq 1 "$ROUNDS"); do
    echo "=== round $r/$ROUNDS $(date '+%F %T') ==="
    bash "$APP/launch-game.sh" "$GAME" >"$SAVE/logs/soak-round-$r.out" 2>&1 &
    LPID=$!
    for s in $(seq 1 "$STAY"); do
        kill -0 "$LPID" 2>/dev/null || break
        sleep 1
    done
    if kill -0 "$LPID" 2>/dev/null; then
        # 向启动器发 TERM，触发其自身的引擎收尾与清理
        kill -TERM "$LPID" 2>/dev/null
        for s in $(seq 1 15); do
            kill -0 "$LPID" 2>/dev/null || break
            sleep 1
        done
        kill -KILL "$LPID" 2>/dev/null || true
        wait "$LPID" 2>/dev/null || true
    fi
    RC_LINE=$(grep '^\[.*\] 退出码' "$SAVE/logs/launcher.log" 2>/dev/null | tail -n 1)
    PEAK=$(grep 'memory peak:' "$SAVE/logs/launcher.log" 2>/dev/null | tail -n 1)
    TRACE=$(tail -n 1 "$SAVE/logs/last-line.txt" 2>/dev/null)
    OOM=$(grep -m1 'Out of memory' "$SAVE/logs/dmesg-oom.txt" 2>/dev/null)
    printf 'round=%s %s | %s | trace=%s | oom=%s\n' \
        "$r" "${RC_LINE:-NO_EXIT_LINE}" "${PEAK:-NO_MEM_CSV}" "${TRACE:-none}" "${OOM:-none}" | tee -a "$SUMMARY"
done

printf 'soak-test done %s\n' "$(date '+%F %T')" | tee -a "$SUMMARY"
echo "SUMMARY: $SUMMARY"
