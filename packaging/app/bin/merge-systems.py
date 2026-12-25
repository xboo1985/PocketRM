#!/usr/bin/env python3
"""Safely add or remove the [rpgss] section in BananaOS systems.conf.

Everything outside the section is preserved byte-for-byte as read. The section
is replaced as a whole, so stale keys from older releases cannot survive.

Usage: merge-systems.py <systems.conf> --install|--remove
"""
import os
import re
import sys

SEC = "rpgss"
SEC_RE = re.compile(r"^\s*\[\s*([^\]]+?)\s*\]\s*$")

RPGSS_BLOCK = [
    "[rpgss]\n",
    "name = RPG Maker XP / VX / VX Ace\n",
    "maker = PocketRM\n",
    "folder = rpgss\n",
    # rgssdir = 文件夹游戏的占位文件（<名字>.rgssdir，内容为文件夹相对路径）。
    # 货架只扫扩展名匹配的文件、不列文件夹，auto-cover.py 会为游戏文件夹自动补占位。
    "ext = zip rgssad rgss2a rgss3a rgssdir\n",
    "run = /data/store/apps/pocketrm/launch-game.sh %ROM%\n",
    # mkxp-z 解释器比 EasyRPG 重，不用 powersave 锁频；真机若掉帧再调 steady。
    "perf = balanced\n",
    "always = yes\n",
    "display = handheld\n",
    "changed = /data/store/apps/pocketrm/bin/auto-cover.py\n",
    "covers = own\n",
]


def split_sections(lines):
    """Yield (section_name_or_None, line) pairs."""
    current = None
    for line in lines:
        match = SEC_RE.match(line)
        if match:
            current = match.group(1).strip().lower()
        yield current, line


def main(argv):
    if len(argv) != 3 or argv[2] not in ("--install", "--remove"):
        print("用法: merge-systems.py <systems.conf> --install|--remove",
              file=sys.stderr)
        return 2

    path, mode = argv[1], argv[2]
    try:
        with open(path, encoding="utf-8", newline="") as handle:
            original = handle.readlines()
    except FileNotFoundError:
        original = []

    kept = [line for section, line in split_sections(original)
            if section != SEC]
    while kept and not kept[-1].strip():
        kept.pop()

    if mode == "--install":
        if kept and not kept[-1].endswith("\n"):
            kept[-1] += "\n"
        if kept:
            kept.append("\n")
        kept.extend(RPGSS_BLOCK)
        result = "installed"
    else:
        if len(kept) == len(original):
            print("absent")
            return 0
        if kept and not kept[-1].endswith("\n"):
            kept[-1] += "\n"
        result = "removed"

    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = path + ".pockettmp"
    with open(tmp, "w", encoding="utf-8", newline="") as handle:
        handle.writelines(kept)
    os.replace(tmp, path)
    print(result)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
