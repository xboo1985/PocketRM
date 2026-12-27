#!/bin/sh
# 手动安装便利脚本：把 ZIP 解压到 /data/store 后运行本脚本。
#   unzip PocketRM-vX.Y.Z-BananaOS-aarch64.zip -d /data/store
#   sh /data/store/install.sh
# 商店自身按 catalog 契约安装，不使用本脚本；仅供手工安装。
set -eu
D=/data/store/apps/pocketrm
[ -f "$D/install.sh" ] || { echo "no app at $D (extract the ZIP into /data/store)" >&2; exit 1; }
chmod +x "$D/"*.sh "$D/bin/"*.py "$D/bin/pkm-bridge-wrap" "$D/runtime/mkxp-z" /data/store/tiles/PocketRM.sh 2>/dev/null || true
sh "$D/install.sh"
echo "PocketRM installed; open the RPG Maker shelf to play."
