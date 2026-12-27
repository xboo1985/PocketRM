#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PocketRM 制作引擎统一识别（纯 Python 标准库，无第三方依赖）。

pocketrm-picker.py（界面显示）、auto-cover.py（RTP 标题图补全）与
launch-game.sh（mkxp.json 的 rgssVersion）共用本模块，保证三处口径完全一致。

识别原则：多信号按可信度排序，绝不把未识别的游戏默认兜底成 RGSS3（VX Ace）。
优先级：
  1. 非 RGSS 强特征（RPG Maker MV / MZ 的 www/data/System.json + js 核心文件）
  2. Data/Scripts.* 实物文件扩展名（.rvdata2=VXAce / .rvdata=VX / .rxdata=XP）
  3. Game.ini 的 Scripts= 路径后缀（加密包无需解密即可读，最稳的文本证据）
  4. Game.ini 的 Library= 宽松正则 rgss10[1-4]/20[0-2]/30[0-2]
  5. 加密档案后缀：Game.rgss3a→3 / Game.rgss2a→2 / Game.rgssad→1（含同名 .rgss*a 任意名）
  6. 仍无明确证据 → rg=0（未知），由调用方决定如何展示或交引擎默认处理。

CLI：
    python3 engine_probe.py --ver <游戏目录>     # 只打印 1 / 2 / 3 / 0
    python3 engine_probe.py --json <游戏目录或zip> # 打印完整 JSON
"""
import json
import os
import re
import sys
import zipfile

MARKERS = ("game.ini", "game.rgss3a", "game.rgss2a", "game.rgssad")

_LABELS = {
    1: "RPG Maker XP · RGSS1",
    2: "RPG Maker VX · RGSS2",
    3: "RPG Maker VX Ace · RGSS3",
}
_KEYS = {1: "XP", 2: "VX", 3: "VXAce"}


def _ini_get(text, key):
    if not text:
        return ""
    m = re.search(r"^\s*%s\s*=\s*(.+?)\s*$" % re.escape(key), text, re.I | re.M)
    return m.group(1).strip() if m else ""


def decode_ini(raw):
    # 掌机精简版 Python 可能未编译 gb18030/cp932 编解码器（抛 LookupError 而非 UnicodeDecodeError），
    # 这里逐个捕获并兜底 UTF-8 replace；Game.ini 的 Library/Scripts 行本身是 ASCII，不受影响。
    for enc in ("utf-8-sig", "gb18030", "cp932"):
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", "replace")


def _ext_to_rg(ext):
    ext = ext.lower()
    if ext == ".rvdata2":
        return 3
    if ext == ".rvdata":
        return 2
    if ext == ".rxdata":
        return 1
    return 0


def probe(names, ini_text=""):
    """返回 {'rg', 'key', 'label', 'evidence'}。

    names 元素可以是纯文件名（含大小写混合）或带目录的相对路径；内部统一转小写并
    同时按完整路径后缀与 basename 匹配，兼容 zip 内带一层顶层目录的结构。
    """
    paths = [n.replace("\\", "/").lower().lstrip("./") for n in (names or [])]
    bnames = [p.rsplit("/", 1)[-1] for p in paths]

    # ---- 非 RGSS：RPG Maker MV / MZ（HTML5 游戏）----
    has_rgss_marker = any(b in MARKERS for b in bnames)
    has_sysjson = any(p.endswith("data/system.json") for p in paths) and \
        any(b == "package.json" or b.startswith("nw") for b in bnames)
    if (has_sysjson or "www/data/system.json" in paths) and not has_rgss_marker:
        if any(b == "rmmz_core.js" or b == "game.rmmzproject" for b in bnames):
            return {"rg": 0, "key": "MZ", "label": "RPG Maker MZ（非RGSS）",
                    "evidence": "MZ: rmmz_core/package.json"}
        return {"rg": 0, "key": "MV", "label": "RPG Maker MV（非RGSS）",
                "evidence": "MV: rpg_core/package.json"}

    # ---- 信号 1：Data/Scripts.* 实物文件扩展名 ----
    file_rg = 0
    file_ext = ""
    for ext, val in (("scripts.rvdata2", 3), ("scripts.rvdata", 2), ("scripts.rxdata", 1)):
        if ext in bnames:
            file_rg, file_ext = val, ext.split(".", 1)[1]
            break

    # ---- 信号 2：Game.ini 的 Scripts= 路径后缀 ----
    ini_scripts = _ini_get(ini_text, "Scripts").lower().strip().strip('"')
    ini_rg = 0
    ini_ext = ""
    for ext in (".rvdata2", ".rvdata", ".rxdata"):
        if ini_scripts.endswith(ext) or ini_scripts.endswith(ext.replace(".", "\\")):
            ini_rg = _ext_to_rg(ext)
            ini_ext = ext[1:]
            break

    if file_rg and ini_rg and file_rg != ini_rg:
        return _rg_result(file_rg, "Data/Scripts.%s (覆ini)" % file_ext)
    if file_rg:
        return _rg_result(file_rg, "Data/Scripts.%s" % file_ext)
    if ini_rg:
        return _rg_result(ini_rg, "Game.ini Scripts=.%s" % ini_ext)

    # ---- 信号 2b：Data/ 下的 RGSS DLL 实物（如 Data/RGSS100J.dll，XP 日文 1.00）----
    for b in bnames:
        m_dll = re.fullmatch(r"rgss(10[0-4]|20[0-2]|30[0-2])[a-z]*\.dll", b)
        if m_dll:
            seg = m_dll.group(1)
            rg = 1 if seg.startswith("10") else (2 if seg.startswith("20") else 3)
            return _rg_result(rg, "DLL: %s" % b)

    # ---- 信号 3：Game.ini（或改名 ini）的 Library 宽松正则 ----
    lib = _ini_get(ini_text, "Library").lower().replace("\\", "/")
    m = re.search(r"rgss\s*(10[0-4]|20[0-2]|30[0-2])", lib)
    if m:
        seg = m.group(1)
        rg = 1 if seg.startswith("10") else (2 if seg.startswith("20") else 3)
        short_lib = lib.rsplit("/", 1)[-1]
        return _rg_result(rg, "Library=%s" % short_lib[:12])

    # ---- 信号 4：加密归档文件后缀（注意 .rgssad 是 XP 的归档）----
    for b, ext in (("game.rgss3a", ".rgss3a"), ("game.rgss2a", ".rgss2a"), ("game.rgssad", ".rgssad")):
        if b in bnames:
            return _rg_result(_ext_to_rg(ext), "归档 %s" % b)
    for suffix, rg in ((".rgss3a", 3), (".rgss2a", 2), (".rgssad", 1)):
        if any(b.endswith(suffix) for b in bnames):
            return _rg_result(rg, "加密包后缀 %s" % suffix)

    return {"rg": 0, "key": "UNKNOWN", "label": "未知引擎（非标准RGSS）",
            "evidence": "未找到明确RGSS特征"}


def _rg_result(rg, evidence):
    return {"rg": rg, "key": _KEYS[rg], "label": _LABELS[rg], "evidence": evidence}


def has_rgss_data(names):
    """是否具备 RGSS 数据特征（即使没有标准 Game.ini，如散装 XP 或改名 ini 的包）。"""
    for n in names or []:
        b = n.replace("\\", "/").lower().rsplit("/", 1)[-1]
        if b in ("scripts.rvdata2", "scripts.rvdata", "scripts.rxdata"):
            return True
        if re.fullmatch(r"rgss(10[0-4]|20[0-2]|30[0-2])[a-z]*\.dll", b):
            return True
    return False


def probe_dir(game_dir):
    """对已解包/散装的本地游戏文件夹做引擎识别（只扫浅层目录，毫秒级完成）。"""
    names = []
    ini_text = ""
    alt_inis = []
    try:
        top = os.listdir(game_dir)
    except OSError:
        top = []
    for fn in top:
        low = fn.lower()
        p = os.path.join(game_dir, fn)
        names.append(fn if os.path.isfile(p) else fn + "/")
        if low == "game.ini":
            try:
                with open(p, "rb") as f:
                    ini_text = decode_ini(f.read())
            except OSError:
                pass
        elif low.endswith(".ini") and os.path.isfile(p):
            alt_inis.append(p)
        if low in ("data", "www", "js"):
            sub = os.path.join(game_dir, fn)
            try:
                for s in os.listdir(sub):
                    names.append(fn + "/" + s)
            except OSError:
                pass
    if not ini_text:
        for p in sorted(alt_inis, key=lambda x: (x.count(os.sep), len(x)))[:5]:
            try:
                t = decode_ini(open(p, "rb").read())
                if _ini_get(t, "Scripts") or _ini_get(t, "Library"):
                    ini_text = t
                    break
            except OSError:
                pass
    return probe(names, ini_text)


def probe_zip(zip_path):
    try:
        with zipfile.ZipFile(zip_path) as z:
            infos = z.infolist()
            names = [i.filename.replace("\\", "/") for i in infos if not i.is_dir()]
            if not any(n.split("/")[-1].lower() in MARKERS for n in names) and not has_rgss_data(names):
                return None
            cands = [i for i in infos if i.filename.lower().endswith("game.ini") and not i.is_dir()]
            cands.sort(key=lambda i: (i.filename.lower().endswith("/game.ini") is False, i.filename.count("/")))
            ini = decode_ini(z.read(cands[0])) if cands else ""
            if not (_ini_get(ini, "Scripts") or _ini_get(ini, "Library")):
                alts = [i for i in infos if i.filename.lower().endswith(".ini") and not i.is_dir()]
                alts.sort(key=lambda i: (i.filename.count("/"), len(i.filename)))
                for ai in alts[:5]:
                    t = decode_ini(z.read(ai))
                    if _ini_get(t, "Scripts") or _ini_get(t, "Library"):
                        ini = t
                        break
            return probe(names, ini)
    except (OSError, zipfile.BadZipFile):
        return None


def main():
    args = sys.argv[1:]
    if len(args) >= 2 and args[0] == "--ver":
        p = args[1]
        r = probe_zip(p) if p.lower().endswith(".zip") else probe_dir(p)
        print((r or {}).get("rg", 0))
        return 0
    if len(args) >= 2 and args[0] == "--json":
        p = args[1]
        r = probe_zip(p) if p.lower().endswith(".zip") else probe_dir(p)
        print(json.dumps(r, ensure_ascii=False))
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
