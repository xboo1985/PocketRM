#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自动封面生成器 — 为 rpgss 目录里缺封面的游戏生成货架文字封面。

用法（在掌机上）：
    python3 auto-cover.py            # 扫描并生成缺的封面
    python3 auto-cover.py --force    # 连已有封面一起重生成
    python3 auto-cover.py --dry-run  # 只列出要处理的游戏

规则：
  * 封面路径 = <roms>/rpgss/media/box/<游戏文件名去扩展名>.png
    （banana-ui 的 box 规则：先 png 后 jpg，按文件名 stem 匹配）
  * v0.2 为纯文字兜底卡片：深蓝渐变 + 居中游戏名 + 底部 PocketRM 标识。
    RGSS 标题画面是引擎运行时渲染的，静态解包拿不到；后续版本可在游戏运行
    时截屏作为封面。
  * 幂等：默认跳过已存在的封面；--force 才覆盖。
  * 只处理游戏文件夹（含 Game.ini / Game.rgss3a / Game.rgss2a / Game.rgssad）
    与 .zip 打包游戏，不碰 media、缓存等目录。

实现说明：掌机无 PIL/ImageMagick，故用 ctypes 调系统 SDL2_ttf 渲染中文，
像素合成后用标准库 zlib 手写 PNG。无任何 pip 依赖。
"""
import os
import sys
import ctypes
import struct
import zlib

# ---------------- 路径与常量 ----------------
ROOTS = [
    p for p in (os.environ.get("RPGSS_DIR", "/data/roms/rpgss"),
                "/run/sd2/roms/rpgss")
    if os.path.isdir(p)
] or ["/data/roms/rpgss"]

FONT = "/usr/share/banana/rnds/fonts/fusion-pixel-12px-proportional-zh_hans.ttf"
FONT_FALLBACKS = [
    FONT,
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/freefont/FreeSans.ttf",
]

W, H = 320, 448
NAME_Y = 250          # 游戏名起始基线附近
LINE_H = 8
BG_TOP = (12, 18, 38)
BG_BOT = (28, 38, 66)
BG_LOW = (18, 20, 28)
LINE_C = (74, 128, 194)
TEXT_C = (255, 255, 255)
BADGE_C = (150, 180, 220)
BADGE = "PocketRM · RPG Maker"

MARKERS = ("game.ini", "game.rgss3a", "game.rgss2a", "game.rgssad")

# ---------------- SDL ctypes ----------------
VP = ctypes.c_void_p


class Color(ctypes.Structure):
    _fields_ = [("r", ctypes.c_ubyte), ("g", ctypes.c_ubyte),
                ("b", ctypes.c_ubyte), ("a", ctypes.c_ubyte)]


class PixelFormat(ctypes.Structure):
    _fields_ = [("format", ctypes.c_uint32), ("palette", VP),
                ("bits_per_pixel", ctypes.c_ubyte), ("bytes_per_pixel", ctypes.c_ubyte),
                ("Rmask", ctypes.c_uint32), ("Gmask", ctypes.c_uint32),
                ("Bmask", ctypes.c_uint32), ("Amask", ctypes.c_uint32)]


class Surface(ctypes.Structure):
    _fields_ = [("flags", ctypes.c_uint32), ("format", ctypes.POINTER(PixelFormat)),
                ("w", ctypes.c_int), ("h", ctypes.c_int), ("pitch", ctypes.c_int),
                ("pixels", VP)]


_sdl = _ttf = None
_font = None


def init_sdl():
    global _sdl, _ttf, _font
    if _sdl is not None:
        return True
    try:
        _sdl = ctypes.CDLL("libSDL2-2.0.so.0")
        _ttf = ctypes.CDLL("libSDL2_ttf-2.0.so.0")
    except OSError:
        _sdl = None
        return False
    _sdl.SDL_Init.argtypes = [ctypes.c_uint32]
    _sdl.SDL_Init(0x00000020)  # VIDEO
    # 未声明 argtypes 时 ctypes 默认按 c_int 传参，64 位指针会被截断 → 段错误
    _sdl.SDL_ConvertSurfaceFormat.restype = VP
    _sdl.SDL_ConvertSurfaceFormat.argtypes = [VP, ctypes.c_uint32, ctypes.c_uint32]
    _sdl.SDL_FreeSurface.argtypes = [VP]
    _ttf.TTF_Init()
    _ttf.TTF_OpenFont.restype = VP
    _ttf.TTF_OpenFont.argtypes = [ctypes.c_char_p, ctypes.c_int]
    _ttf.TTF_RenderUTF8_Blended.restype = VP
    _ttf.TTF_RenderUTF8_Blended.argtypes = [VP, ctypes.c_char_p, Color]
    _ttf.TTF_SizeUTF8.restype = ctypes.c_int
    _ttf.TTF_SizeUTF8.argtypes = [VP, ctypes.c_char_p,
                                   ctypes.POINTER(ctypes.c_int),
                                   ctypes.POINTER(ctypes.c_int)]
    _ttf.TTF_CloseFont.argtypes = [VP]
    for fp in FONT_FALLBACKS:
        if os.path.isfile(fp):
            _font = _ttf.TTF_OpenFont(fp.encode("utf-8"), 28)
            if _font:
                break
    return True


def surface_rgba(surf):
    if not surf:
        return None
    conv = _sdl.SDL_ConvertSurfaceFormat(surf, 0x16462004, 0)
    target = conv or surf
    S = ctypes.cast(target, ctypes.POINTER(Surface)).contents
    w, h, pitch = S.w, S.h, S.pitch
    raw = (ctypes.c_ubyte * (pitch * h)).from_address(S.pixels)
    out = bytearray(w * h * 4)
    for y in range(h):
        row = y * pitch
        dst = y * w * 4
        for x in range(w):
            src = row + x * 4
            out[dst + x * 4 + 0] = raw[src + 3]
            out[dst + x * 4 + 1] = raw[src + 2]
            out[dst + x * 4 + 2] = raw[src + 1]
            out[dst + x * 4 + 3] = raw[src + 0]
    if conv:
        _sdl.SDL_FreeSurface(conv)
    return w, h, out


def render_text(text, size=28, color=TEXT_C, max_w=W - 32):
    if not _font:
        return None
    data = text.encode("utf-8")
    fp = next((p for p in FONT_FALLBACKS if os.path.isfile(p)), None)
    if not fp:
        return None
    while size >= 14:
        f = _ttf.TTF_OpenFont(fp.encode("utf-8"), size)
        if not f:
            size -= 2
            continue
        tw = ctypes.c_int()
        th = ctypes.c_int()
        _ttf.TTF_SizeUTF8(f, data, ctypes.byref(tw), ctypes.byref(th))
        if tw.value <= max_w:
            surf = _ttf.TTF_RenderUTF8_Blended(
                f, data, Color(color[0], color[1], color[2], 255))
            result = surface_rgba(surf)
            if surf:
                _sdl.SDL_FreeSurface(surf)
            _ttf.TTF_CloseFont(f)
            return result
        _ttf.TTF_CloseFont(f)
        size -= 2
    return None


# ---------------- 图片合成 ----------------
def lerp(a, b, t):
    return int(a + (b - a) * t)


def new_canvas():
    buf = bytearray(W * H * 3)
    mid = 300
    for y in range(H):
        if y < mid:
            t = y / max(1, mid - 1)
            r, g, b = (lerp(BG_TOP[i], BG_BOT[i], t) for i in range(3))
        else:
            r, g, b = BG_LOW
        row = y * W * 3
        for x in range(W):
            buf[row + x * 3] = r
            buf[row + x * 3 + 1] = g
            buf[row + x * 3 + 2] = b
    # 分隔线
    for y in range(mid, mid + LINE_H):
        row = y * W * 3
        for x in range(W):
            buf[row + x * 3] = LINE_C[0]
            buf[row + x * 3 + 1] = LINE_C[1]
            buf[row + x * 3 + 2] = LINE_C[2]
    return buf


def paste(buf, text_img, y0, x_center=True):
    tw, th, data = text_img
    x0 = (W - tw) // 2 if x_center else 16
    for y in range(th):
        dy = y0 + y
        if dy >= H:
            break
        for x in range(tw):
            dx = x0 + x
            if dx >= W:
                break
            si = (y * tw + x) * 4
            a = data[si + 3]
            if a <= 8:
                continue
            di = (dy * W + dx) * 3
            for c in range(3):
                v = data[si + c]
                if a < 255:
                    v = int(buf[di + c] * (255 - a) / 255 + v * a / 255)
                buf[di + c] = max(0, min(255, v))


def write_png(path, buf):
    raw = bytearray()
    for y in range(H):
        raw.append(0)
        raw.extend(buf[y * W * 3:(y + 1) * W * 3])

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data +
                struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    ihdr = struct.pack(">IIBBBBB", W, H, 8, 2, 0, 0, 0)
    png = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) +
           chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(png)


# ---------------- 游戏发现 ----------------
def is_game_dir(p):
    try:
        names = [n.lower() for n in os.listdir(p)]
        return any(m in names for m in MARKERS)
    except OSError:
        return False


def find_games(root):
    games = []
    try:
        names = os.listdir(root)
    except OSError:
        return games
    for name in names:
        p = os.path.join(root, name)
        if name.startswith(".") or name in ("media", "_rtp", ".pocketrm-cache"):
            continue
        stem = os.path.splitext(name)[0]
        low = name.lower()
        if low.endswith(".zip"):
            games.append((stem, p))
        elif os.path.isdir(p) and is_game_dir(p):
            games.append((stem, p))
        elif os.path.isdir(p):
            # 兼容分类子目录嵌套（如 rpgss/<分类>/<游戏>/），再下一层找游戏文件夹
            try:
                for sub in os.listdir(p):
                    sp = os.path.join(p, sub)
                    if os.path.isdir(sp) and is_game_dir(sp):
                        games.append((os.path.splitext(sub)[0], sp))
            except OSError:
                pass
    return games


def cover_dst(root, stem):
    """封面落点：优先同卡 media/box；同卡不可写时回落到 /data。

    注意：本脚本同时被菜单当作 changed = 回调（新增游戏后自动补封面），
    菜单会监视整个系统目录（含 media/box）。所以这里绝不能在目录里写
    探测文件——写一次就触发一次「games folder changed」，菜单重新扫描
    又调 changed，形成死循环。可写性只在真正要写 PNG 时用 try 判断。
    """
    return os.path.join(root, "media", "box", stem + ".png")


def fallback_dst(stem):
    box = "/data/roms/rpgss/media/box"
    os.makedirs(box, exist_ok=True)
    return os.path.join(box, stem + ".png")


def process(stem, path, root, force, dry):
    dst = cover_dst(root, stem)
    if not force and os.path.isfile(dst):
        return "skip"
    if dry:
        return "would"
    buf = new_canvas()
    name = render_text(stem)
    if name:
        paste(buf, name, NAME_Y)
    badge = render_text(BADGE, size=16, color=BADGE_C)
    if badge:
        paste(buf, badge, H - 40)
    try:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        write_png(dst, buf)
    except OSError:
        write_png(fallback_dst(stem), buf)
    return "made"


POINTER_EXT = ".rgssdir"


def ensure_pointer(root, stem, path):
    """文件夹游戏在 rpgss 根目录放一个 <名字>.rgssdir 占位文件。

    货架（banana-ui）只列扩展名匹配 ext 的文件、不列文件夹；system 段的
    ext 里已加 rgssdir，launch-game.sh 收到占位文件后读第一行（游戏文件夹
    相对 rpgss 根的路径）切回真正的文件夹启动。文件夹本身不用改名/压缩。
    已存在则不动——本函数是 changed 回调里跑的，写新文件会再触发一次重扫，
    第二次运行看到文件已在就停。
    """
    if not os.path.isdir(path):
        return False
    ptr = os.path.join(root, stem + POINTER_EXT)
    if os.path.exists(ptr):
        return False
    try:
        rel = os.path.relpath(path, root).replace("\\", "/")
        with open(ptr, "w", encoding="utf-8") as f:
            f.write(rel + "\n")
        return True
    except OSError:
        return False


def main():
    args = sys.argv[1:]
    force = "--force" in args
    dry = "--dry-run" in args

    games = []
    for root in ROOTS:
        games.extend((root,) + g for g in find_games(root))
    if not games:
        print("no games found in", ROOTS)
        return 0
    if not dry:
        for root, stem, path in games:
            if ensure_pointer(root, stem, path):
                print("pointer:", stem + POINTER_EXT)
    if not dry and not init_sdl():
        print("SDL2_ttf unavailable", file=sys.stderr)
        return 1

    made = skipped = would = failed = 0
    for root, stem, path in sorted(games, key=lambda g: g[1]):
        try:
            r = process(stem, path, root, force, dry)
        except Exception as e:
            print("FAIL", stem, e, file=sys.stderr)
            failed += 1
            continue
        if r == "made":
            made += 1
            print("made:", stem + ".png")
        elif r == "skip":
            skipped += 1
        else:
            would += 1
            print("would:", stem + ".png")
    print("done: made=%d skipped=%d would=%d failed=%d" % (made, skipped, would, failed))
    return 0


if __name__ == "__main__":
    sys.exit(main())
