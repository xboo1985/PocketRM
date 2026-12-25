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