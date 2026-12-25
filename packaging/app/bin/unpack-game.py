#!/usr/bin/env python3
"""把 RGSS 游戏的 ZIP 解包到可写缓存目录，供 mkxp-z 直接读取游戏文件夹。

ZIP 里游戏可能套了一层或多层目录；这里找到最浅的 RGSS 标志文件
（Game.ini / Game.rgss3a / Game.rgss2a / Game.rgssad），只解包它所在目录的
子树，并把内容平铺到缓存根目录，使标志文件恰好落在根目录。

同时把游戏放到 /data 可写分区，引擎存档就写在缓存/存档目录里，重启不丢。

用法: python3 unpack-game.py <game.zip> <cache_dir>
成功返回 0；缓存目录由调用方负责失效（源 mtime+size 变化才重建）。
"""
import os
import shutil
import sys
import zipfile

MARKERS = ("game.ini", "game.rgss3a", "game.rgss2a", "game.rgssad")


def main():
    if len(sys.argv) != 3:
        print("usage: unpack-game.py <game.zip> <cache_dir>", file=sys.stderr)
        return 2
    src, dst = sys.argv[1], sys.argv[2]
    try:
        z = zipfile.ZipFile(src)
    except Exception as exc:
        print("unpack-game: cannot open %s: %s" % (src, exc), file=sys.stderr)
        return 1

    with z:
        names = z.namelist()
        hits = [n for n in names
                if n.rsplit("/", 1)[-1].lower() in MARKERS]
        if not hits:
            print("unpack-game: no Game.ini / Game.rgss* in %s" % src, file=sys.stderr)
            return 1
        # 最浅、最短的标志路径就是游戏入口
        hits.sort(key=lambda n: (n.count("/"), len(n)))
        marker = hits[0]
        base = marker.rsplit("/", 1)[0] + "/" if "/" in marker else ""

        tmp = dst + ".tmp"
        shutil.rmtree(tmp, ignore_errors=True)
        os.makedirs(tmp, exist_ok=True)
        try:
            for info in z.infolist():
                name = info.filename
                if not name.startswith(base):
                    continue
                rel = name[len(base):]
                if not rel or info.is_dir():
                    continue
                if rel.startswith("/") or ".." in rel.split("/"):
                    continue
                out = os.path.join(tmp, rel)
                parent = os.path.dirname(out)
                if parent:
                    os.makedirs(parent, exist_ok=True)
                with z.open(info) as fin, open(out, "wb") as fout:
                    shutil.copyfileobj(fin, fout)
        except Exception as exc:
            print("unpack-game: extract failed: %s" % exc, file=sys.stderr)
            shutil.rmtree(tmp, ignore_errors=True)
            return 1

    ok = any(name.lower() in MARKERS for name in os.listdir(tmp))
    if not ok:
        print("unpack-game: marker missing after extract", file=sys.stderr)
        shutil.rmtree(tmp, ignore_errors=True)
        return 1
    shutil.rmtree(dst, ignore_errors=True)
    os.rename(tmp, dst)
    return 0


if __name__ == "__main__":
    sys.exit(main())
