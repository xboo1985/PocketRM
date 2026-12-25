#!/bin/bash
# 列出可用游戏：pocketrm-scan.sh [--json]
set -u
OUT="${1:-}"
found=0
for base in /run/sd2/roms/rpgss /data/roms/rpgss; do
    [ -d "$base" ] || continue
    # 最多 4 层
    while IFS= read -r ini; do
        d="$(dirname "$ini")"
        case "$d" in */_rtp*) continue ;; esac
        ver="?"
        lib="$(grep -a -m1 '^Library=' "$ini" 2>/dev/null | cut -d= -f2 | tr -d '\r')"
        case "$lib" in *RGSS3*) ver="VXAce";; *RGSS2*) ver="VX";; *RGSS1*) ver="XP";; esac
        if [ "$OUT" = "--json" ]; then
            printf '{"path":"%s","version":"%s"}\n' "$d" "$ver"
        else
            printf '%-6s %s\n' "$ver" "$d"
        fi
        found=1
    done < <(find "$base" -maxdepth 4 -name Game.ini 2>/dev/null)
    while IFS= read -r a; do
        d="$(dirname "$a")"
        case "$d" in */_rtp*) continue ;; esac
        if [ "$OUT" = "--json" ]; then printf '{"path":"%s","version":"VXAce"}\n' "$d"; else printf '%-6s %s\n' "VXAce" "$d"; fi
        found=1
    done < <(find "$base" -maxdepth 4 -name 'Game.rgss3a' 2>/dev/null)
done
[ "$found" = 1 ] || echo "（没有找到游戏，请把游戏文件夹放进 roms/rpgss/）" >&2
