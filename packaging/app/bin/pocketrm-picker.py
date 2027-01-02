#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""PocketRM 双屏启动器（P1 静态原型）。

纯 Python 标准库 + ctypes 调系统 SDL2 / SDL2_image / SDL2_ttf，无第三方依赖。
本阶段只做「扫描 + 排版 + 出图」，输出上屏/下屏 PNG 供评审；
后续阶段把 present() 换成写 /dev/shm/pocketrm-ui 由桥接送上屏即可。

用法（掌机或任意 Linux）：
    pocketrm-picker.py --render-png <输出目录>      # 输出 top.png / bottom.png
    pocketrm-picker.py --dump-index                 # 打印扫描到的索引 JSON
    pocketrm-picker.py --sel 2 --page 1             # 指定选中项与页码出图
    pocketrm-picker.py --screen settings            # 出设置页（下屏）
"""
import argparse
import ctypes
import glob
import hashlib
import json
import os
import re
import shutil
import signal
import struct
import subprocess
import sys
import threading
import time
import unicodedata
import urllib.request
import zipfile
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import engine_probe
except Exception:
    engine_probe = None

W, H = 640, 480
FONT_PATH = "/usr/share/banana/rnds/fonts/fusion-pixel-12px-proportional-zh_hans.ttf"
UI_FONT_SCALE = 1.5
BUNDLED_FONT_DIR = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "fonts"))
DEFAULT_UI_FONT = os.path.join(BUNDLED_FONT_DIR, "NotoSansSC-Medium.otf")
_UI_FONT_PATH = DEFAULT_UI_FONT if os.path.isfile(DEFAULT_UI_FONT) else FONT_PATH
ROOTS = ["/data/roms/rpgss", "/run/sd2/roms/rpgss"]
SAVE_ROOT = "/run/sd2/roms/savestates/rpgss"
INDEX_PATH = "/data/roms/rpgss/.pocketrm-cache/index.json"

# ---------- 调色板 ----------
BG = (13, 16, 19)
BG2 = (19, 22, 26)
PANEL = (18, 22, 26)
LINE = (42, 48, 54)
TXT = (232, 234, 234)
DIM = (139, 148, 155)
FAINT = (96, 104, 112)
ACC = (245, 197, 66)
ACC_HI = (255, 226, 130)
GRN = (108, 192, 112)
ORG = (224, 165, 74)
RED = (224, 92, 92)

# ---------- SDL2 ----------
SDL_INIT_VIDEO = 0x20


class SDL_Rect(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int), ("y", ctypes.c_int),
                ("w", ctypes.c_int), ("h", ctypes.c_int)]


class SDL_Color(ctypes.Structure):
    _fields_ = [("r", ctypes.c_ubyte), ("g", ctypes.c_ubyte),
                ("b", ctypes.c_ubyte), ("a", ctypes.c_ubyte)]


class SDL_PixelFormat(ctypes.Structure):
    _fields_ = [("format", ctypes.c_uint32), ("palette", ctypes.c_void_p),
                ("BitsPerPixel", ctypes.c_ubyte), ("BytesPerPixel", ctypes.c_ubyte),
                ("padding", ctypes.c_ubyte * 2), ("Rmask", ctypes.c_uint32),
                ("Gmask", ctypes.c_uint32), ("Bmask", ctypes.c_uint32),
                ("Amask", ctypes.c_uint32), ("Rloss", ctypes.c_ubyte),
                ("Gloss", ctypes.c_ubyte), ("Bloss", ctypes.c_ubyte),
                ("Aloss", ctypes.c_ubyte), ("Rshift", ctypes.c_ubyte),
                ("Gshift", ctypes.c_ubyte), ("Bshift", ctypes.c_ubyte),
                ("Ashift", ctypes.c_ubyte)]


class SDL_Surface(ctypes.Structure):
    _fields_ = [("flags", ctypes.c_uint32), ("format", ctypes.POINTER(SDL_PixelFormat)),
                ("w", ctypes.c_int), ("h", ctypes.c_int), ("pitch", ctypes.c_int),
                ("pixels", ctypes.c_void_p)]


from collections import OrderedDict
_SURF_CACHE = OrderedDict()
_sdl = ctypes.CDLL("libSDL2-2.0.so.0")
try:
    _img = ctypes.CDLL("libSDL2_image-2.0.so.0")
except OSError:
    _img = None
_ttf = ctypes.CDLL("libSDL2_ttf-2.0.so.0")

_sdl.SDL_Init.argtypes = [ctypes.c_uint32]
_sdl.SDL_PollEvent.argtypes = [ctypes.c_void_p]
_sdl.SDL_PollEvent.restype = ctypes.c_int
_sdl.SDL_CreateRGBSurface.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_int,
                                      ctypes.c_int, ctypes.c_uint32, ctypes.c_uint32,
                                      ctypes.c_uint32, ctypes.c_uint32]
_sdl.SDL_CreateRGBSurface.restype = ctypes.c_void_p
_sdl.SDL_FreeSurface.argtypes = [ctypes.c_void_p]
_sdl.SDL_FillRect.argtypes = [ctypes.c_void_p, ctypes.POINTER(SDL_Rect), ctypes.c_uint32]
_sdl.SDL_UpperBlitScaled.argtypes = [ctypes.c_void_p, ctypes.POINTER(SDL_Rect),
                                     ctypes.c_void_p, ctypes.POINTER(SDL_Rect)]
_sdl.SDL_UpperBlit.argtypes = [ctypes.c_void_p, ctypes.POINTER(SDL_Rect),
                               ctypes.c_void_p, ctypes.POINTER(SDL_Rect)]
_sdl.SDL_SetSurfaceBlendMode.argtypes = [ctypes.c_void_p, ctypes.c_int]
_sdl.SDL_SetSurfaceAlphaMod.argtypes = [ctypes.c_void_p, ctypes.c_ubyte]
_sdl.SDL_SetSurfaceColorMod.argtypes = [ctypes.c_void_p, ctypes.c_ubyte,
                                        ctypes.c_ubyte, ctypes.c_ubyte]
if _img:
    _img.IMG_Init.argtypes = [ctypes.c_int]
    _img.IMG_Load.argtypes = [ctypes.c_char_p]
    _img.IMG_Load.restype = ctypes.c_void_p
_ttf.TTF_Init.argtypes = []
_ttf.TTF_OpenFont.argtypes = [ctypes.c_char_p, ctypes.c_int]
_ttf.TTF_OpenFont.restype = ctypes.c_void_p
_ttf.TTF_RenderUTF8_Blended.argtypes = [ctypes.c_void_p, ctypes.c_char_p, SDL_Color]
_ttf.TTF_RenderUTF8_Blended.restype = ctypes.c_void_p
_ttf.TTF_SizeUTF8.argtypes = [ctypes.c_void_p, ctypes.c_char_p,
                              ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int)]
for _fn, _at, _rt in (
    ("TTF_FontFaceFamilyName", [ctypes.c_void_p], ctypes.c_char_p),
    ("TTF_GlyphIsProvided", [ctypes.c_void_p, ctypes.c_uint16], ctypes.c_int),
    ("TTF_CloseFont", [ctypes.c_void_p], None),
):
    if hasattr(_ttf, _fn):
        getattr(_ttf, _fn).argtypes = _at
        getattr(_ttf, _fn).restype = _rt

SDL_INIT_VIDEO = 0x00000020
SDL_INIT_JOYSTICK = 0x00000200
SDL_INIT_GAMECONTROLLER = 0x00002000
ABGR8888 = 0x16762004  # 内存字节序 R,G,B,A，与桥接 SHM 的 RGBA8888 一致
# 必须显式声明：缺了 restype，ctypes 会把 64 位指针按 int 截断，写帧时直接段错误
_sdl.SDL_ConvertSurfaceFormat.restype = ctypes.c_void_p
_sdl.SDL_ConvertSurfaceFormat.argtypes = [ctypes.c_void_p, ctypes.c_uint32,
                                          ctypes.c_uint32]

# 双屏桥接模式下 SDL 不直接开窗：内存里画，帧推给 /dev/shm 由桥接上屏。
# 手柄（方向键/A/Y/X/B/START）走 SDL_JOYSTICK，和 mkxp-z 用的是同一套。
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
_sdl.SDL_Init(SDL_INIT_VIDEO | SDL_INIT_JOYSTICK | SDL_INIT_GAMECONTROLLER)
if _img:
    _img.IMG_Init(0x00000002 | 0x00000001)  # PNG | JPG
_ttf.TTF_Init()

RMASK, GMASK, BMASK, AMASK = 0x00FF0000, 0x0000FF00, 0x000000FF, 0xFF000000  # ARGB8888
SDL_BLENDMODE_BLEND = 1



def surf(w, h):
    return _sdl.SDL_CreateRGBSurface(0, w, h, 32, RMASK, GMASK, BMASK, AMASK)


def sdl_rect(x, y, w, h):
    return SDL_Rect(int(x), int(y), int(w), int(h))


def rgb(color):
    r, g, b = color[:3]
    return (0xFF << 24) | (r << 16) | (g << 8) | b


class Canvas:
    """一块 SDL 表面 + 文本宽度缓存 + TTF 纹理缓存。"""

    _fonts = {}
    _textsurf = {}
    _checker = {}
    _carts = {}

    def __init__(self, w=W, h=H):
        self.w, self.h = w, h
        self.s = surf(w, h)
        self.clear(BG)

    def font(self, size):
        # 启动器界面字体与游戏内字体解耦：按 (路径, 字号) 缓存句柄
        fpath = _UI_FONT_PATH or FONT_PATH
        f = Canvas._fonts.get((fpath, size))
        if f is None:
            px = max(1, int(round(size * UI_FONT_SCALE)))
            f = _ttf.TTF_OpenFont(fpath.encode(), px)
            if not f and fpath != FONT_PATH:
                fpath = FONT_PATH
                f = _ttf.TTF_OpenFont(FONT_PATH.encode(), px)
            if f:
                Canvas._fonts[(fpath, size)] = f
        return f

    def clear(self, color):
        _sdl.SDL_FillRect(self.s, None, rgb(color))

    def rect(self, x, y, w, h, color, alpha=None):
        r = sdl_rect(x, y, w, h)
        if alpha is None:
            _sdl.SDL_FillRect(self.s, ctypes.byref(r), rgb(color))
            return
        tmp = surf(max(1, int(w)), max(1, int(h)))
        _sdl.SDL_FillRect(tmp, None, rgb(color))
        _sdl.SDL_SetSurfaceBlendMode(tmp, SDL_BLENDMODE_BLEND)
        _sdl.SDL_SetSurfaceAlphaMod(tmp, int(alpha))
        _sdl.SDL_UpperBlit(tmp, None, self.s, ctypes.byref(r))
        _sdl.SDL_FreeSurface(tmp)

    def frame(self, x, y, w, h, color, width=1):
        self.rect(x, y, w, width, color)
        self.rect(x, y + h - width, w, width, color)
        self.rect(x, y, width, h, color)
        self.rect(x + w - width, y, width, h, color)

    def checker(self, x, y, w, h, s=4):
        """棋盘底纹：只生成一次缓存 surface，之后整块 Blit（原逐格 rect 每屏约 1.2 万次 ctypes 调用）。"""
        key = (int(w), int(h), int(s))
        pat = Canvas._checker.get(key)
        if pat is None:
            pat = Canvas(int(w), int(h))
            ww, hh = int(w), int(h)
            yy = 0
            row = 0
            while yy < hh:
                xx = (s if row % 2 == 0 else 0)
                while xx < ww:
                    pat.rect(xx, yy, min(s, ww - xx), min(s, hh - yy), BG2)
                    xx += s * 2
                yy += s
                row += 1
            Canvas._checker[key] = pat
        _sdl.SDL_UpperBlit(pat.s, None, self.s, ctypes.byref(sdl_rect(x, y, int(w), int(h))))

    def text_size(self, s, size=12):
        wo = ctypes.c_int(0)
        ho = ctypes.c_int(0)
        _ttf.TTF_SizeUTF8(self.font(size), s.encode("utf-8"),
                          ctypes.byref(wo), ctypes.byref(ho))
        return wo.value, ho.value

    def text(self, x, y, s, size=12, color=TXT):
        """左上角对齐绘制，返回宽度。"""
        if not s:
            return 0
        key = (s, size, color)
        ts = Canvas._textsurf.get(key)
        if ts is None:
            ts = _ttf.TTF_RenderUTF8_Blended(
                self.font(size), s.encode("utf-8"),
                SDL_Color(color[0], color[1], color[2], 255))
            Canvas._textsurf[key] = ts
            if len(Canvas._textsurf) > 256:
                Canvas._textsurf.pop(next(iter(Canvas._textsurf)))
        r = sdl_rect(x, y, 0, 0)
        _sdl.SDL_UpperBlit(ts, None, self.s, ctypes.byref(r))
        return self.text_size(s, size)[0]

    def text_right(self, xr, y, s, size=12, color=TXT):
        w = self.text_size(s, size)[0]
        self.text(xr - w, y, s, size, color)
        return w

    def text_center(self, xc, y, s, size=12, color=TXT):
        w = self.text_size(s, size)[0]
        self.text(xc - w // 2, y, s, size, color)
        return w

    def ellipsis(self, s, maxw, size=12):
        if self.text_size(s, size)[0] <= maxw:
            return s
        while s and self.text_size(s + "…", size)[0] > maxw:
            s = s[:-1]
        return s + "…"

    def wrap(self, s, maxw, size=12):
        lines, cur = [], ""
        for ch in s:
            if ch == "\n":
                lines.append(cur)
                cur = ""
                continue
            if cur and self.text_size(cur + ch, size)[0] > maxw:
                lines.append(cur)
                cur = ch
            else:
                cur += ch
        if cur:
            lines.append(cur)
        return lines

    def poster(self, path, x, y, w, h, fallback_icon=""):
        """纯竖版封面：等比完整缩放居中（不裁切、不压暗、无模糊铺底、无卡带壳），
        预缩放成表面缓存，外圈只画 1px 细边框。缺封面时框内放系统图标兜底。"""
        w, h = int(w), int(h)
        src_path = path if (path and os.path.isfile(path)) else ""
        if not src_path and fallback_icon and os.path.isfile(fallback_icon):
            src_path = fallback_icon
        st_m = st_size = 0
        if src_path:
            try:
                st = os.stat(src_path)
                st_m, st_size = st.st_mtime, st.st_size
            except OSError:
                pass
        # 以 320:448 竖版比例框定封面外框，整页上下左右对齐
        ph = h
        pw = int(round(h * 320.0 / 448.0))
        px = int(x) + (w - pw) // 2
        py = int(y)
        key = (src_path, st_m, st_size, pw, ph)
        master = Canvas._carts.get(key)
        if master is not None:
            Canvas._carts.pop(key, None)
            Canvas._carts[key] = master
        else:
            if _img is None:
                return False
            master = surf(pw, ph)
            _sdl.SDL_SetSurfaceBlendMode(master, 0)
            _sdl.SDL_FillRect(master, None, rgb((20, 24, 28)))
            art = _img.IMG_Load(src_path.encode()) if src_path else None
            if art:
                ss = ctypes.cast(art, ctypes.POINTER(SDL_Surface)).contents
                aw, ah = ss.w, ss.h
                if aw > 0 and ah > 0:
                    k = min(pw / aw, ph / ah)
                    dw, dh = max(1, int(round(aw * k))), max(1, int(round(ah * k)))
                    _sdl.SDL_SetSurfaceBlendMode(art, 0)
                    _sdl.SDL_UpperBlitScaled(
                        art, None, master,
                        ctypes.byref(sdl_rect((pw - dw) // 2, (ph - dh) // 2, dw, dh)))
                _sdl.SDL_FreeSurface(art)
            _sdl.SDL_SetSurfaceBlendMode(master, SDL_BLENDMODE_BLEND)
            Canvas._carts[key] = master
            while len(Canvas._carts) > 24:
                _, old = Canvas._carts.popitem(last=False)
                _sdl.SDL_FreeSurface(old)
        self.frame(px - 1, py - 1, pw + 2, ph + 2, LINE, 1)
        _sdl.SDL_SetSurfaceBlendMode(master, SDL_BLENDMODE_BLEND)
        _sdl.SDL_UpperBlit(master, None, self.s,
                           ctypes.byref(sdl_rect(px, py, pw, ph)))
        return True

    def image(self, path, x, y, w, h, mode="fit"):
        """贴图；mode=fit 等比缩放居中，fill 等比铺满并裁剪居。带小 LRU 缓存避免重绘反复解码 PNG。"""
        if not path or not os.path.isfile(path) or _img is None:
            return False
        try:
            st = os.stat(path)
            key = (path, int(st.st_mtime), st.st_size)
        except OSError:
            key = (path, 0, 0)
        src = _SURF_CACHE.get(key)
        if src:
            _SURF_CACHE.move_to_end(key)
        else:
            src = _img.IMG_Load(path.encode())
            if not src:
                return False
            _SURF_CACHE[key] = src
            while len(_SURF_CACHE) > 24:
                _, old = _SURF_CACHE.popitem(last=False)
                _sdl.SDL_FreeSurface(old)
        ss = ctypes.cast(src, ctypes.POINTER(SDL_Surface)).contents
        sw, sh = ss.w, ss.h
        if sw <= 0 or sh <= 0:
            _sdl.SDL_FreeSurface(src)
            return False
        if mode == "fit":
            k = min(w / sw, h / sh)
            dw, dh = max(1, int(sw * k)), max(1, int(sh * k))
            _sdl.SDL_UpperBlitScaled(src, None, self.s,
                                     ctypes.byref(sdl_rect(x + (w - dw) // 2,
                                                           y + (h - dh) // 2, dw, dh)))
        else:
            k = max(w / sw, h / sh)
            dw, dh = max(1, int(sw * k)), max(1, int(sh * k))
            sr = sdl_rect((dw - w) // 2, (dh - h) // 2, int(w), int(h))
            _sdl.SDL_UpperBlitScaled(src, ctypes.byref(sr), self.s,
                                     ctypes.byref(sdl_rect(x, y, w, h)))
        return True

    # ---- 输出 ----
    def save_png(self, path):
        s = ctypes.cast(self.s, ctypes.POINTER(SDL_Surface)).contents
        w, h, pitch = s.w, s.h, s.pitch
        rows = []
        base = s.pixels
        for y in range(h):
            rows.append(ctypes.string_at(base + y * pitch, w * 4))
        raw = b"".join(b"\x00" + r for r in rows)
        px = bytearray()
        for y in range(h):
            row = rows[y]
            for x in range(w):
                b, g, r = row[x * 4], row[x * 4 + 1], row[x * 4 + 2]
                px += bytes((r, g, b))
        _write_png(path, w, h, bytes(px))
        return path


# ---------------- 双屏输出（复用系统里的 DRM 桥接） ----------------
BRIDGE_BIN = (os.environ.get("PKRM_BRIDGE_BIN")
              or "/data/store/apps/easyrpg/bin/easyrpg-app-bridge")
BRIDGE_WRAP = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pkm-bridge-wrap")
BRIDGE_PID = "/run/banana/pocketrm-app-bridge.pid"
def _log_path(name):
    d = "/data/banana/logs"
    try:
        if os.path.isdir(d) and os.access(d, os.W_OK):
            return os.path.join(d, name)
    except OSError:
        pass
    return os.path.join("/tmp", name)


BRIDGE_LOG = _log_path("pocketrm-app-bridge.log")
SHM_TOP = "/dev/shm/easyrpg-app-top"
SHM_BOTTOM = "/dev/shm/easyrpg-app-bottom"
HDR = 64
FRAME = W * H * 4
SHM_SIZE = HDR + FRAME * 2
MAGIC = 0x45525055  # "ERPU"
READY_BIT = 1


def surface_rgba(surf_ptr):
    """把画好的 SDL 表面转成 RGBA8888 字节串（转换交给 SDL 的 C 代码）。"""
    conv = _sdl.SDL_ConvertSurfaceFormat(surf_ptr, ABGR8888, 0)
    if not conv:
        return None
    ss = ctypes.cast(conv, ctypes.POINTER(SDL_Surface)).contents
    pitch, h, w = ss.pitch, ss.h, ss.w
    if pitch == w * 4:
        data = ctypes.string_at(ss.pixels, pitch * h)
    else:
        data = b"".join(ctypes.string_at(ss.pixels + y * pitch, w * 4)
                        for y in range(h))
    _sdl.SDL_FreeSurface(conv)
    return data


class ShmCanvas:
    """640x480 RGBA8888 双缓冲 SHM 画布（协议与 easyrpg 桥接一致）。"""

    def __init__(self, path):
        import mmap
        fd = os.open(path, os.O_RDWR | os.O_CREAT, 0o600)
        if os.fstat(fd).st_size != SHM_SIZE:
            os.ftruncate(fd, SHM_SIZE)
        self.mm = mmap.mmap(fd, SHM_SIZE)
        os.close(fd)
        struct.pack_into("<IIIIIII", self.mm, 0, MAGIC, 1, 0, 0, 0, 0, 0)
        self.seq = 0

    def ready(self):
        return bool(struct.unpack_from("<B", self.mm, 33)[0] & READY_BIT)

    def present(self, buf):
        idx = self.seq & 1
        off = HDR + idx * FRAME
        self.mm[off:off + FRAME] = buf
        struct.pack_into("<I", self.mm, 16, idx)   # 先写 frame_index
        struct.pack_into("<I", self.mm, 8, self.seq + 1)  # 再抬 seq
        self.seq += 1

    def touch(self):
        w = struct.unpack_from("<I", self.mm, 20)[0]
        ack = struct.unpack_from("<I", self.mm, 24)[0]
        if w == ack:
            return None
        x, y = struct.unpack_from("<hh", self.mm, 28)
        t = struct.unpack_from("<B", self.mm, 32)[0]
        struct.pack_into("<I", self.mm, 24, w)
        return x, y, t

    def close(self):
        try:
            self.mm.close()
        except Exception:
            pass


class Bridge:
    """启动/停止 DRM 桥接：它独占两块 DSI 屏，把 SHM 帧贴上去并回写触摸。"""

    def __init__(self):
        self.top = None
        self.bottom = None
        self.pid = 0
        self.proc = None

    def _alive(self):
        if self.proc is not None:
            return self.proc.poll() is None
        if not self.pid:
            return False
        try:
            with open("/proc/%d/stat" % self.pid) as fh:
                if fh.read().rsplit(")", 1)[1].strip().startswith("Z"):
                    return False
            os.kill(self.pid, 0)
            return True
        except OSError:
            return False

    def start(self, timeout=4.0):
        if not os.path.isfile(BRIDGE_BIN):
            print("pocketrm: 缺少双屏桥接 %s" % BRIDGE_BIN, file=sys.stderr)
            return False
        self.stop()  # 先停掉本实例旧桥接并回收僵尸，再建新 SHM
        # 清理上次异常残留的 pid 文件中的桥接（仅限确认为桥接命令行的进程，避免误杀复用 PID）
        try:
            old_pid = int(open(BRIDGE_PID).read().strip())
            cmdline = open("/proc/%d/cmdline" % old_pid, "rb").read().decode("utf-8", "replace")
            if old_pid != os.getpid() and ("easyrpg-app-bridge" in cmdline or "mock_bridge" in cmdline):
                os.kill(old_pid, 15)
                time.sleep(0.1)
        except (OSError, ValueError):
            pass
        try:
            for f in (SHM_TOP, SHM_BOTTOM):
                try:
                    os.unlink(f)
                except OSError:
                    pass
            self.top = ShmCanvas(SHM_TOP)
            self.bottom = ShmCanvas(SHM_BOTTOM)
            # 先铺黑，避免桥接起来瞬间闪上一帧旧画面
            black = bytes(FRAME)
            self.top.present(black)
            self.bottom.present(black)
            log = open(BRIDGE_LOG, "ab")
            try:
                # 经纯 C 静态小壳启动：内核 PDEATHSIG 保证 picker 死亡时桥接必被杀，fork 与 exec 间零 Python 代码
                if os.path.isfile(BRIDGE_WRAP):
                    try:
                        os.chmod(BRIDGE_WRAP, 0o755)
                    except OSError:
                        pass
                    argv = [BRIDGE_WRAP, BRIDGE_BIN]
                else:
                    argv = [BRIDGE_BIN]
                p = subprocess.Popen(argv, stdin=subprocess.DEVNULL,
                                     stdout=log, stderr=log, close_fds=True)
            finally:
                log.close()
        except OSError as exc:
            print("pocketrm: 启动桥接失败 %s: %s" % (BRIDGE_BIN, exc), file=sys.stderr)
            self.stop()
            return False
        self.proc = p
        self.pid = p.pid
        try:
            with open(BRIDGE_PID, "w") as fh:
                fh.write(str(p.pid))
        except OSError:
            pass
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            if p.poll() is not None:
                print("pocketrm: 桥接退出 rc=%s，见 %s" % (p.returncode, BRIDGE_LOG),
                      file=sys.stderr)
                self.stop()
                return False
            if self.top.ready() and self.bottom.ready():
                return True
            time.sleep(0.05)
        print("pocketrm: 桥接就绪超时，见 %s" % BRIDGE_LOG, file=sys.stderr)
        self.stop()
        return False

    def present(self, top_canvas, bottom_canvas):
        tb = surface_rgba(top_canvas.s)
        bb = surface_rgba(bottom_canvas.s)
        if tb:
            self.top.present(tb)
        if bb:
            self.bottom.present(bb)

    def touch(self):
        return self.bottom.touch() if self.bottom else None

    def stop(self):
        # 同时给包装进程 pkm-bridge-wrap 和真正的桥接子进程 easyrpg-app-bridge 发信号：
        # 只杀外层包装 pid 时，bridge 子进程可能晚半拍才退出，导致 mkxp-z 建窗时 DRM 仍未完全释放。
        pids = set()
        if self.pid:
            pids.add(self.pid)
        try:
            pidf = int(open(BRIDGE_PID).read().strip())
            pids.add(pidf)
        except Exception:
            pass
        for p in glob.glob("/proc/[0-9]*/stat"):
            try:
                parts = open(p).read().rsplit(")", 1)[1].split()
                ppid = int(parts[1])  # state 是 parts[0]，ppid 是 parts[1]
                pid = int(p.split("/")[2])
                if self.pid and ppid == self.pid:
                    pids.add(pid)
            except Exception:
                continue

        def _pid_alive_or_zombie(pid):
            try:
                with open("/proc/%d/stat" % pid) as fh:
                    st = fh.read().rsplit(")", 1)[1].strip().startswith("Z")
                    return not st
            except OSError:
                return False

        for pid in pids:
            try:
                os.kill(pid, 15)
            except OSError:
                pass
        deadline = time.monotonic() + 1.2
        while time.monotonic() < deadline and any(_pid_alive_or_zombie(p) for p in pids):
            time.sleep(0.05)
        for pid in pids:
            if _pid_alive_or_zombie(pid):
                try:
                    os.kill(pid, 9)
                except OSError:
                    pass
        if self.proc is not None:
            try:
                self.proc.wait(timeout=2)
            except Exception:
                pass
        self.pid = 0
        self.proc = None
        for c in (self.top, self.bottom):
            if c:
                c.close()
        self.top = self.bottom = None
        for f in (BRIDGE_PID, SHM_TOP, SHM_BOTTOM):
            try:
                os.unlink(f)
            except OSError:
                pass
        # 给内核 DRM master 释放留一拍缓冲，再让 mkxp-z 去抢卡
        time.sleep(0.2)


def _write_png(path, w, h, rgb_bytes):
    def chunk(tag, data):
        c = struct.pack(">I", len(data)) + tag + data
        return c + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    raw = bytearray()
    stride = w * 3
    for y in range(h):
        raw.append(0)
        raw += rgb_bytes[y * stride:(y + 1) * stride]
    png = b"\x89PNG\r\n\x1a\n"
    png += chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
    png += chunk(b"IDAT", zlib.compress(bytes(raw), 9))
    png += chunk(b"IEND", b"")
    with open(path, "wb") as fh:
        fh.write(png)


# ---------------- 扫描 ----------------
MARKERS = ("game.ini", "game.rgss3a", "game.rgss2a", "game.rgssad")


_GBK = None


def _gbk_table():
    """掌机 Python 3.14 裁掉了 _codecs_cn，GBK 只能靠随包的 pm_gbk.bin。"""
    global _GBK
    if _GBK is not None:
        return _GBK
    tbl = {}
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pm_gbk.bin")
    try:
        with open(path, "rb") as fh:
            data = zlib.decompress(fh.read())
        for i in range(0, len(data) - 3, 4):
            code, uni = struct.unpack_from("<HH", data, i)
            tbl[code] = chr(uni)
    except (OSError, zlib.error, struct.error):
        tbl = {}
    _GBK = tbl
    return tbl


def gbk_decode(raw):
    tbl = _gbk_table()
    out = []
    i, n = 0, len(raw)
    while i < n:
        b = raw[i]
        if b < 0x80:
            out.append(chr(b))
            i += 1
        elif i + 1 < n:
            out.append(tbl.get((b << 8) | raw[i + 1], "?"))
            i += 2
        else:
            out.append("?")
            i += 1
    return "".join(out)


def _score(text):
    """给一段解码结果打分：汉字/假名加分，Latin-1 补充区（乱码特征）重罚。"""
    sc = 0
    for ch in text:
        o = ord(ch)
        if 0x4E00 <= o <= 0x9FFF or 0x3040 <= o <= 0x30FF:
            sc += 3
        elif 0x00A0 <= o <= 0x00FF or 0x0100 <= o <= 0x017F:
            sc -= 6
        elif ch == "\ufffd":
            sc -= 20
        elif o < 128:
            sc += 1
    return sc


def _decode(raw):
    """Game.ini 编码很杂：UTF-8、GBK，还有被搬运组二次转码成 "Ð¡ºìÃ±" 的。
    逐个候选解码后打分，取最像人话的那个。"""
    try:
        # 严格 UTF-8 能过就一定是 UTF-8，别让"汉字多"的错觉把 GBK 解码顶上去
        best = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        best = max((gbk_decode(raw), raw.decode("cp1252", "replace")), key=_score)
    # 二次乱码修复：latin-1 位面文本压回字节后按 GBK 再解一次（"Ð¡ºìÃ±" → 小红帽）
    try:
        fixed = gbk_decode(best.encode("latin-1", "ignore"))
    except UnicodeEncodeError:
        fixed = ""
    if fixed.strip() and _score(fixed) > _score(best):
        best = fixed
    # 老 Game.ini 有只用 \r 换行的，统一一下，否则 Title 会把下一行吞进来
    return best.replace("\r\n", "\n").replace("\r", "\n")


WATERMARK = ("资源", "seeacg", "更多", "www.", "http", "解压密码", "公众号")


def clean_title(t):
    """去掉搬运组尾巴：「BLACK SOULS - 更多资源请访问：seeacg.vip」→「BLACK SOULS」。"""
    if not t:
        return t
    t = t.strip()
    for _ in range(3):
        cut = None
        for sep in (" - ", " \u2014 ", "-", "\uff1a", ":", "\uff0c", ",", "|", "\u3011"):
            if sep in t:
                head, tail = t.rsplit(sep, 1)
                if head.strip() and any(k in tail.lower() for k in WATERMARK):
                    cut = head.strip()
                    break
        if not cut:
            break
        t = cut
    return t


def _ini_get(text, key):
    m = re.search(r"^\s*%s\s*=\s*(.+?)\s*$" % re.escape(key), text,
                  re.I | re.M)
    return m.group(1).strip() if m else ""


def rgss_version(names, ini_text=""):
    """兼容旧调用的包装：返回 RGSS 版本 1/2/3，识别不出返回 0（不再默认 3）。"""
    if engine_probe is not None:
        return engine_probe.probe(names, ini_text).get("rg", 0)
    lib = _ini_get(ini_text, "Library").lower()
    if "rgss3" in lib:
        return 3
    if "rgss2" in lib:
        return 2
    if "rgss1" in lib:
        return 1
    low = [n.lower() for n in names]
    if "game.rgss3a" in low:
        return 3
    if "game.rgss2a" in low:
        return 2
    if "game.rgssad" in low:
        return 1
    return 0


def size_of(path):
    if os.path.isfile(path):
        return os.path.getsize(path)
    total = 0
    for r, _d, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(r, f))
            except OSError:
                pass
    return total


def human(n):
    for unit in ("B", "KB", "MB", "GB"):
        if n < 1024 or unit == "GB":
            return ("%d %s" % (n, unit)) if unit == "B" else ("%.0f %s" % (n, unit))
        n /= 1024.0


def cover_for(stem):
    for root in ROOTS:
        for ext in (".png", ".jpg", ".jpeg"):
            p = os.path.join(root, "media", "box", stem + ext)
            if os.path.isfile(p):
                return p
    return ""


def cache_dir_for(path):
    # 缓存键与 launch-game.sh 一致：md5(游戏路径)[:12]
    return "/data/roms/rpgss/.pocketrm-cache/" + hashlib.md5(
        path.encode("utf-8", "replace")).hexdigest()[:12]


# 非游戏进度存档的文件名黑名单（配置/音量/记录/全局CG开关等），实测掌机上会出现
# Volume.rvdata2(12B)、Record.rvdata2(4B)、savec.rvdata(875B) 等非槽位文件。
_SAVE_BLACKLIST = ("config", "volume", "record", "savec", "keyconfig",
                   "setting", "sysdata", "system", "scripts", "keyboard")


def game_save_id(stem):
    """与 launch-game.sh 第 90 行完全一致的 ID 清洗规则。"""
    s = re.sub(r"[^\w.-]+", "_", stem or "", flags=re.UNICODE).strip("._-")
    return s or "pocketrm-game"


def _is_valid_save_file(path, fn):
    fl = fn.lower()
    if not fl.endswith((".rvdata2", ".rvdata", ".rxdata")):
        return None
    stem = fl.rsplit(".", 1)[0]
    if any(b in stem for b in _SAVE_BLACKLIST):
        return None
    try:
        if not os.path.isfile(path):
            return None
        st = os.stat(path)
        if st.st_size < 64:
            return None
        with open(path, "rb") as f:
            if f.read(2) != b"\x04\x08":
                return None
        return st
    except OSError:
        return None


def save_dirs_for(g):
    """游戏存档实际所在的候选目录（按优先级排列）。
    实测掌机：mkxp-z 以 gameFolder 为工作目录，RGSS 存档直接写在该目录顶层
    （zip 游戏即解包缓存目录 /data/roms/rpgss/.pocketrm-cache/<md5>，切勿扫它的 Data/ 子目录，
    里面是 Actors.rvdata2 等数据库！）；另外兼容 XDG_DATA_HOME($SAVE/data) 顶层。
    """
    dirs = []
    kind = g.get("kind")
    path = g.get("path") or ""
    if kind == "zip":
        dirs.append(cache_dir_for(path))
    elif kind == "folder" and path:
        dirs.append(path)
        sdir = os.path.join(path, "Save")
        if os.path.isdir(sdir):
            dirs.append(sdir)
    sid = game_save_id(g.get("stem") or os.path.splitext(os.path.basename(path))[0])
    for root in (SAVE_ROOT, "/data/roms/savestates/rpgss"):
        dirs.append(os.path.join(root, sid, "data"))
    return dirs


def save_stats_for(g):
    """返回 (有效存档个数, 最近存档 mtime, 主存档目录)。只统计顶层槽位文件，不递归数据库目录。"""
    seen_inodes = set()
    count = 0
    last = 0
    dir_counts = {}
    for d in save_dirs_for(g):
        if not os.path.isdir(d):
            continue
        try:
            fns = os.listdir(d)
        except OSError:
            continue
        for fn in fns:
            p = os.path.join(d, fn)
            st = _is_valid_save_file(p, fn)
            if st is None:
                continue
            ino_key = (st.st_dev, st.st_ino)
            if ino_key in seen_inodes:
                continue
            seen_inodes.add(ino_key)
            count += 1
            if st.st_mtime > last:
                last = st.st_mtime
            dir_counts[d] = dir_counts.get(d, 0) + 1
    best_dir = max(dir_counts.items(), key=lambda kv: kv[1])[0] if dir_counts else ""
    return count, int(last) if last else 0, best_dir


def rtp_state(rgss):
    """检查 RTP 是否真正可用：Graphics 目录必须存在且非空（卡1 _rtp 下有只有空壳子目录的假 RTP）。"""
    if rgss not in (1, 2, 3):
        return False, ""
    name = {1: "XP", 2: "VX", 3: "VXAce"}[rgss]
    for root in ("/run/sd2/roms/rpgss/_rtp", "/data/roms/rpgss/_rtp"):
        d = os.path.join(root, name)
        gdir = os.path.join(d, "Graphics")
        if os.path.isdir(gdir):
            try:
                if os.listdir(gdir):
                    return True, d
            except OSError:
                pass
    return False, ""


# ---------------- 在线安装 RTP ----------------
# 官方三套 RTP 不随主包分发（合计约 250 MB）。设置页第 11 项进入安装页，从 GitHub Release
# 在线下载（直连失败自动尝试加速镜像）→ SHA256 校验 → 解压到卡内 roms/rpgss/_rtp/<ENG>/，
# 与 launch-game.sh 的「卡上放 zip 自动展开」共用同一目录与校验口径（Graphics 非空）。
RTP_RELEASE_URL = "https://github.com/xboo1985/PocketRM/releases/download/v0.2.11"
RTP_MIRRORS = ("", "https://ghfast.top/", "https://gh-proxy.com/")  # 依次尝试：直连 → 加速镜像
RTP_PACKS = (
    ("XP", "RPG Maker XP · RGSS1", "20.3 MB",
     "e4eea94372a2b026cea27f3ae76ea3ae82d7a408e43f5148badb2352311e2fc0"),
    ("VX", "RPG Maker VX · RGSS2", "39.0 MB",
     "8ab7ddea5ca0a53d60e83710e25a0a2aee168c780d6b326527dbab8bd9748883"),
    ("VXAce", "RPG Maker VX Ace · RGSS3", "193.2 MB",
     "ff382954c244388bfcf604708688b5b1a103ee0ccd287356bf3376cabc22b4f6"),
)
RTP_JOB = {"state": "idle", "eng": "", "got": 0, "total": 0, "pct": 0, "msg": "", "refresh": False}
RTP_ROW_Y0, RTP_ROW_STEP, RTP_ROW_H = 74, 74, 64


def rtp_dir_ok(eng):
    """ENG（XP/VX/VXAce）素材是否已就位：Graphics 目录存在且非空。"""
    for root in ("/run/sd2/roms/rpgss/_rtp", "/data/roms/rpgss/_rtp"):
        gdir = os.path.join(root, eng, "Graphics")
        if os.path.isdir(gdir):
            try:
                if os.listdir(gdir):
                    return True
            except OSError:
                pass
    return False


def rtp_install_root():
    """安装目标卡：优先卡2（外置 SD，容量大），不可用则退回卡1 内部存储。"""
    for root in ("/run/sd2", "/data"):
        if os.path.isdir(root) and os.access(root, os.W_OK):
            return root
    return "/data"


_RTP_VAL_CACHE = {"t": 0.0, "s": ""}


def rtp_settings_value():
    """设置页「在线安装 RTP」行的值：已安装套数（2 秒缓存，避免每帧 listdir）。"""
    now = time.monotonic()
    if now - _RTP_VAL_CACHE["t"] > 2.0:
        ok = [e for e, _lbl, _sz, _sha in RTP_PACKS if rtp_dir_ok(e)]
        n = len(ok)
        _RTP_VAL_CACHE["t"] = now
        _RTP_VAL_CACHE["s"] = (tr("已装 %d/3：%s", "%d/3 installed: %s") % (n, " ".join(ok))) if ok \
            else tr("未安装任何一套", "None installed")
    return _RTP_VAL_CACHE["s"]


def _rtp_worker(eng, urlname, sha):
    root = os.path.join(rtp_install_root(), "roms", "rpgss", "_rtp")
    part = os.path.join(root, ".dl-%s.part" % eng)
    url = "%s/%s" % (RTP_RELEASE_URL, urlname)
    try:
        os.makedirs(root, exist_ok=True)
        # 卡内剩余空间粗校验：解包后约为压缩包 2~3 倍，按 4 倍留余量
        mb = {"XP": 21, "VX": 40, "VXAce": 195}[eng]
        free = shutil.disk_usage(root).free / (1024 * 1024)
        if free < mb * 4:
            raise RuntimeError(tr("卡内空间不足（剩 %.0f MB，需约 %d MB）",
                                  "Not enough free space (%.0f MB left, need ~%d MB)") % (free, mb * 4))
        data = hashlib.sha256()
        got = 0
        last_err = None
        for mirror in RTP_MIRRORS:
            try:
                req = urllib.request.Request(mirror + url, headers={"User-Agent": "PocketRM-picker"})
                with urllib.request.urlopen(req, timeout=30) as resp, open(part, "wb") as fh:
                    RTP_JOB["total"] = int(resp.headers.get("Content-Length") or 0)
                    while True:
                        chunk = resp.read(262144)
                        if not chunk:
                            break
                        fh.write(chunk)
                        data.update(chunk)
                        got += len(chunk)
                        RTP_JOB["got"] = got
                        RTP_JOB["pct"] = (got * 100 // RTP_JOB["total"]) if RTP_JOB["total"] else 0
                last_err = None
                break
            except Exception as ex:
                last_err = ex
                got = 0
                RTP_JOB["got"] = 0
                RTP_JOB["pct"] = 0
                try:
                    os.unlink(part)
                except OSError:
                    pass
        if last_err:
            raise RuntimeError(tr("下载失败（直连与镜像均已尝试）：%s",
                                  "Download failed (direct + mirrors tried): %s") % last_err)
        if data.hexdigest() != sha:
            raise RuntimeError(tr("SHA256 校验不符，安装包可能损坏，已删除",
                                  "SHA256 mismatch; package corrupted and removed"))
        # 解包（zip 顶层即 <ENG>/Audio|Graphics|Fonts）；拒绝可疑路径（zip slip），先入临时目录再替换
        tmpd = os.path.join(root, ".in-%s" % eng)
        shutil.rmtree(tmpd, ignore_errors=True)
        with zipfile.ZipFile(part) as zf:
            for m in zf.namelist():
                if m.startswith("/") or ".." in m.split("/"):
                    raise RuntimeError(tr("压缩包内含异常路径，已拒绝安装",
                                          "Unsafe path in zip; install refused"))
            zf.extractall(tmpd)
        src = os.path.join(tmpd, eng)
        gdir = os.path.join(src, "Graphics")
        if not (os.path.isdir(gdir) and os.listdir(gdir)):
            raise RuntimeError(tr("压缩包内缺少 Graphics 素材，内容异常",
                                  "Graphics set missing in zip; bad package"))
        dst = os.path.join(root, eng)
        if os.path.isdir(dst):
            shutil.rmtree(dst, ignore_errors=True)
        os.rename(src, dst)
        shutil.rmtree(tmpd, ignore_errors=True)
        os.unlink(part)
        RTP_JOB["state"] = "done"
        RTP_JOB["pct"] = 100
        RTP_JOB["msg"] = tr("%s RTP 已安装到 %s（下次启动游戏即生效）",
                            "%s RTP installed to %s (effective on next launch)") % (eng, root)
    except Exception as ex:
        RTP_JOB["state"] = "error"
        RTP_JOB["msg"] = str(ex)
        try:
            os.unlink(part)
        except Exception:
            pass
    finally:
        RTP_JOB["refresh"] = True


def rtp_start_install(idx):
    """后台线程下载安装第 idx 套 RTP；同一时间只允许一个任务。"""
    if RTP_JOB["state"] == "running":
        return False
    eng, _lbl, _sz, sha = RTP_PACKS[idx]
    RTP_JOB.update(state="running", eng=eng, got=0, total=0, pct=0, msg="", refresh=False)
    threading.Thread(target=_rtp_worker, args=(eng, "PocketRM-RTP-%s.zip" % eng, sha),
                     daemon=True).start()
    return True


def _shallow_names(path, top_names):
    """收集目录游戏顶层文件名 + Data/www/js 下的文件名（小写，供引擎识别；避免遍历上千张素材）。"""
    out = list(top_names)
    for sub in ("Data", "data", "www", "js"):
        sp = os.path.join(path, sub)
        if os.path.isdir(sp):
            try:
                for f in os.listdir(sp):
                    out.append(sub + "/" + f.lower())
            except OSError:
                pass
    return [n.lower() for n in out]


def scan():
    games = []
    for card, root in ((1, ROOTS[0]), (2, ROOTS[1])):
        if not os.path.isdir(root):
            continue
        for name in sorted(os.listdir(root)):
            if name.startswith(".") or name in ("media", "_rtp"):
                continue
            path = os.path.join(root, name)
            kind = None
            ini = ""
            names = []
            title = ""
            if os.path.isdir(path):
                if name.endswith(".rgssdir"):
                    continue
                raw_top = os.listdir(path)
                low_basenames = [f.lower() for f in raw_top]
                kind = "folder" if any(m in low_basenames for m in MARKERS) else None
                if kind:
                    names = _shallow_names(path, raw_top)
                    for ini_fn in ("Game.ini", "game.ini"):
                        p = os.path.join(path, ini_fn)
                        if os.path.isfile(p):
                            try:
                                ini = _decode(open(p, "rb").read())
                            except OSError:
                                ini = ""
                            break
                    title = clean_title(_ini_get(ini, "Title")) or name
            elif name.lower().endswith(".zip"):
                kind = "zip"
                try:
                    with zipfile.ZipFile(path) as z:
                        names = [i.filename.replace("\\", "/").lower() for i in z.infolist() if not i.is_dir()]
                        if any(n.rsplit("/", 1)[-1] in MARKERS for n in names):
                            cands = [i for i in z.infolist()
                                     if i.filename.lower().endswith("game.ini") and not i.is_dir()]
                            cands.sort(key=lambda i: (not i.filename.lower().endswith("/game.ini"), i.filename.count("/")))
                            if cands:
                                ini = _decode(z.read(cands[0]))
                        else:
                            kind = None
                except (OSError, zipfile.BadZipFile):
                    kind = None
                title = clean_title(_ini_get(ini, "Title")) or name[:-4]
            if not kind:
                continue
            if engine_probe is not None:
                eres = engine_probe.probe(names, ini)
            else:
                rg0 = rgss_version(names, ini)
                eres = {"rg": rg0, "key": {1: "XP", 2: "VX", 3: "VXAce"}.get(rg0, ""),
                        "label": {1: "RPG Maker XP · RGSS1", 2: "RPG Maker VX · RGSS2",
                                  3: "RPG Maker VX Ace · RGSS3"}.get(rg0, "未知引擎"),
                        "evidence": "基础特征识别"}
            rg = eres["rg"]
            size = size_of(path)
            stem = name[:-4] if kind == "zip" else name
            g = {
                "path": path, "kind": kind, "card": card, "title": title,
                "stem": stem,
                "rgss": rg, "engine_label": eres["label"], "engine_key": eres["key"],
                "engine_evidence": eres["evidence"], "size": size,
                "cover": cover_for(stem),
                "cache": cache_dir_for(path),
                "rtp": False, "rtp_dir": "",
            }
            ok, rtpdir = rtp_state(rg)
            g["rtp"], g["rtp_dir"] = ok, rtpdir
            scount, slast, sdir = save_stats_for(g)
            g["saves"], g["save_last"], g["save_dir"] = scount, slast, sdir
            g["mtime"] = int(os.path.getmtime(path))
            games.append(g)
    return games


def current_sig():
    """游戏目录顶层条目签名（路径/大小/修改时间）：增删或替换同名 zip 后签名改变触发重扫。"""
    items = []
    for root in ROOTS:
        if not os.path.isdir(root):
            continue
        try:
            names = sorted(os.listdir(root))
        except OSError:
            continue
        for name in names:
            if name.startswith(".") or name in ("media", "_rtp") or name.endswith(".rgssdir"):
                continue
            p = os.path.join(root, name)
            try:
                st = os.stat(p)
                items.append((p, int(st.st_mtime), st.st_size))
            except OSError:
                pass
    return hashlib.md5(repr(items).encode("utf-8", "replace")).hexdigest()


def load_index():
    try:
        with open(INDEX_PATH, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def build_index():
    games = scan()
    return {"version": 2, "scanned_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "games": games}


def refresh_game_fields(g):
    """轻量刷新单个游戏的动态字段（封面、存档数、最近存档时间），返回是否有变化。"""
    changed = False
    stem = g.get("stem") or os.path.splitext(os.path.basename(g.get("path", "")))[0]
    old_cov = g.get("cover") or ""
    new_cov = cover_for(stem)
    if old_cov != new_cov or (old_cov and not os.path.isfile(old_cov)):
        g["cover"] = new_cov
        changed = True
    sc, sl, sd = save_stats_for(g)
    if (sc, sl) != (g.get("saves"), g.get("save_last")):
        g["saves"], g["save_last"], g["save_dir"] = sc, sl, sd
        changed = True
    return changed


# ---------------- 排版 ----------------
ENGINE = {1: "RPG Maker XP · RGSS1", 2: "RPG Maker VX · RGSS2", 3: "RPG Maker VX Ace · RGSS3"}
CARD = {1: "卡1", 2: "卡2"}

# 界面语言：zh / en；运行时由 load_settings() 与设置页切换同步更新
_CUR_LANG = "zh"


def set_cur_lang(lang):
    global _CUR_LANG
    _CUR_LANG = "en" if lang == "en" else "zh"


def tr(zh, en):
    return zh if _CUR_LANG == "zh" else en


def card_label(cid):
    return tr("卡%d", "Card %d") % cid


def filter_labels():
    return [tr("全部", "All"), tr("卡1", "Card 1"), tr("卡2", "Card 2")]


COLS, ROWS = 4, 2
CELL_W, CELL_H, GAP, MARGIN = 150, 186, 6, 10
COVER_H = 136
COVER_CAPTION_SIZE = 8  # 12px 原生像素字：150px 宽封面格可容纳更多标题


def top_screen(games, sel=0, page=1, filt=0):
    c = Canvas()
    c.checker(0, 0, W, H)
    # 顶栏（2 倍字：高 50）
    c.rect(0, 0, W, 50, (15, 18, 21))
    c.rect(0, 49, W, 1, LINE)
    logo_w = c.text_size("PocketRM", 12)[0] + 22
    c.frame(10, 7, logo_w, 36, ACC, 2)
    c.text(21, 13, "PocketRM", 12, ACC)
    ver_s = "v" + APP_VERSION
    ver_x = 10 + logo_w + 10
    c.text(ver_x, 13, ver_s, 12, DIM)
    chips = [(lb, i == filt) for i, lb in enumerate(filter_labels())]
    x = ver_x + c.text_size(ver_s, 12)[0] + 14
    for label, on in chips:
        w = c.text_size(label, 12)[0] + 24
        c.rect(x, 8, w, 34, (38, 32, 16) if on else (22, 26, 30))
        c.frame(x, 8, w, 34, ACC if on else LINE, 1)
        c.text_center(x + w // 2, 13, label, 12, ACC if on else DIM)
        x += w + 8
    c.text_right(W - 12, 13, c.ellipsis(tr("%d 个游戏", "%d games") % len(games), 170, 12), 12, DIM)

    per = COLS * ROWS
    start = (page - 1) * per
    chunk = games[start:start + per]
    for i, g in enumerate(chunk):
        col, row = i % COLS, i // COLS
        x0 = MARGIN + col * (CELL_W + GAP)
        y0 = 52 + row * (CELL_H + 6)
        idx = start + i
        is_sel = (idx == sel)
        c.rect(x0, y0, CELL_W, CELL_H, PANEL)
        # 纯竖版封面：不带卡带壳、不带模糊底，等比完整显示
        icon_fallback = os.path.join(_ASSETS_DIR, "icon.png")
        c.poster(g["cover"], x0, y0, CELL_W, COVER_H, fallback_icon=icon_fallback)
        c.text(x0 + 6, y0 + COVER_H + 4,
               c.ellipsis(g["title"], CELL_W - 12, COVER_CAPTION_SIZE),
               COVER_CAPTION_SIZE, ACC if is_sel else TXT)
        meta = "%s·%s" % (card_label(g["card"]), human(g["size"]).replace(" ", ""))
        if (g["saves"] and
            c.text_size(meta + "·" + tr("%d档", "%dsv") % g["saves"],
                        COVER_CAPTION_SIZE)[0] <= CELL_W - 12):
            meta += "·" + tr("%d档", "%dsv") % g["saves"]
        c.text(x0 + 6, y0 + COVER_H + 22,
               c.ellipsis(meta, CELL_W - 12, COVER_CAPTION_SIZE),
               COVER_CAPTION_SIZE, DIM)
        if is_sel:
            c.frame(x0 - 1, y0 - 1, CELL_W + 2, CELL_H + 2, ACC, 2)
            for cx, cy, dx, dy in ((x0 - 1, y0 - 1, 1, 1), (x0 + CELL_W + 1, y0 - 1, -1, 1),
                                   (x0 - 1, y0 + CELL_H + 1, 1, -1),
                                   (x0 + CELL_W + 1, y0 + CELL_H + 1, -1, -1)):
                c.rect(min(cx, cx + 9 * dx), cy, 10, 3, ACC_HI)
                c.rect(cx, min(cy, cy + 9 * dy), 3, 10, ACC_HI)

    pages = max(1, (len(games) + per - 1) // per)
    dy = 454
    dw = 22
    x = (W - (pages * (dw + 8) - 8)) // 2
    for i in range(pages):
        c.rect(x, dy, dw, 6, ACC if i + 1 == page else (60, 66, 72))
        x += dw + 8
    c.text_right(W - 12, dy - 12, tr("L/R 翻页  %d/%d", "L/R Page  %d/%d") % (page, pages), 12, DIM)
    return c


def _read_app_version():
    try:
        vp = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "VERSION")
        v = open(vp, "r", encoding="utf-8").read().strip()
        return v or "0.3.1"
    except Exception:
        return "0.3.1"


APP_VERSION = _read_app_version()
_ASSETS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets")
_DESC_DB_CACHE = {}  # path -> (signature, parsed_obj_or_none, derived_maps)


def _load_desc_db(path):
    """按 mtime+size 缓存简介库 JSON；文件被替换后下次查询自动重载，无需重启启动器。"""
    try:
        st = os.stat(path)
        sig = (int(st.st_mtime), st.st_size)
    except OSError:
        return None, None
    ent = _DESC_DB_CACHE.get(path)
    if ent and ent[0] == sig:
        return ent[1], ent[2]
    try:
        with open(path, encoding="utf-8") as fh:
            data = json.load(fh)
    except (OSError, ValueError):
        data = None
    derived = None
    if path.endswith("gameinfo.json") and isinstance(data, dict):
        entries = data.get("entries") or {}
        stem_map, title_map, games_nkey = {}, {}, {}
        for k, v in (data.get("by_stem") or {}).items():
            stem_map[_nkey(k)] = v
        for k, v in (data.get("by_title") or {}).items():
            title_map[_nkey(k)] = v
        for k in (data.get("games") or {}):
            nk = _nkey(k)
            if nk:
                games_nkey[nk] = k
        derived = {"entries": entries, "stem_map": stem_map,
                   "title_map": title_map, "games_nkey": games_nkey}
    _DESC_DB_CACHE[path] = (sig, data, derived)
    return data, derived


def _nkey(s):
    """与 rmdb 简介库 build_pocketrm.py 完全一致的归一化规则。"""
    s = unicodedata.normalize("NFKC", s or "").lower()
    s = re.sub(r"\s*(v|ver\.?|版本?)\s*\d+(\.\d+)*.*$", "", s)
    s = re.sub(r"\.(exe|zip|rar|7z|iso|js)$", "", s)
    return re.sub(r"[^0-9a-z\u3040-\u30ff\u4e00-\u9fff]+", "", s)


def _strip_junk_title(s):
    s = s or ""
    s = re.split(r"(?i)seeacg|更多资源|请访问[:：]|https?://", s, maxsplit=1)[0]
    return s.strip(" \t-—_:：·")


def _desc_candidates(g):
    stem = g.get("stem") or ""
    base = os.path.basename(g.get("path") or "")
    for ext in (".zip", ".rgssdir"):
        if base.lower().endswith(ext):
            base = base[:-len(ext)]
            break
    title = _strip_junk_title(g.get("title") or "")
    s_clean = _strip_junk_title(stem)
    b_clean = _strip_junk_title(base)
    stem_keys = []
    all_keys = []

    def push(k, is_stem=False):
        if len(k) >= 2:
            if is_stem and k not in stem_keys:
                stem_keys.append(k)
            if k not in all_keys:
                all_keys.append(k)

    for raw in (s_clean, b_clean):
        push(_nkey(raw), is_stem=True)
    push(_nkey(title))
    for raw in (title, s_clean):
        m = re.sub(r"^\s*(?:\[[^\]]{1,16}\]|【[^】]{1,16}】)\s*", "", raw)
        if m and m != raw:
            push(_nkey(m))
    for raw in (title, s_clean):
        m = re.sub(r"(简体中文版|繁体中文版|中文汉化版|汉化版|完全版|完整版|重制版|正式版)$", "", raw).strip(" -—_·")
        if m and m != raw:
            push(_nkey(m))
    return stem_keys, all_keys


def _gameinfo_entry(gi, derived, ref):
    entries = derived.get("entries") or {}
    val = entries.get(ref) if isinstance(ref, str) and ref in entries else ref
    if isinstance(val, str):
        e = entries.get(val)
        val = e if isinstance(e, dict) else {"desc": val}
    if isinstance(val, dict) and val.get("desc"):
        return val
    return None


def desc_for(g):
    gi, gi_der = _load_desc_db(os.path.join(_ASSETS_DIR, "gameinfo.json"))
    rmdb, _ = _load_desc_db(os.path.join(_ASSETS_DIR, "rmdb.json"))
    stem_keys, all_keys = _desc_candidates(g)
    title = g.get("title") or ""
    stem = g.get("stem") or ""

    def fmt_src(author, year, fallback):
        author = (author or "").strip()
        year = (str(year) if year else "").strip()
        if author and year:
            return "%s · %s" % (author, year)
        return author or year or fallback

    # 1) 用户自定义 / 手工覆盖：gameinfo.json 的 games 段（最高优先级）
    custom_src = tr("自定义简介", "Custom")
    builtin_src = tr("内置简介", "Built-in")
    if isinstance(gi, dict) and gi_der:
        games = gi.get("games") or {}
        for k in (title, stem):
            if k in games:
                e = _gameinfo_entry(gi, gi_der, games[k])
                if e:
                    return e["desc"].strip(), fmt_src(e.get("author"), e.get("year"), custom_src)
        for nk in all_keys:
            if nk in gi_der["games_nkey"]:
                e = _gameinfo_entry(gi, gi_der, gi_der["games_nkey"][nk])
                if e:
                    return e["desc"].strip(), fmt_src(e.get("author"), e.get("year"), custom_src)
        # 2) 内置专属补充层：by_stem（区分 BS1/BS2 等近似名） → by_title
        for nk in stem_keys:
            if nk in gi_der["stem_map"]:
                e = _gameinfo_entry(gi, gi_der, gi_der["stem_map"][nk])
                if e:
                    return e["desc"].strip(), fmt_src(e.get("author"), e.get("year"), builtin_src)
        t_nk = _nkey(_strip_junk_title(title))
        if t_nk in gi_der["title_map"]:
            e = _gameinfo_entry(gi, gi_der, gi_der["title_map"][t_nk])
            if e:
                return e["desc"].strip(), fmt_src(e.get("author"), e.get("year"), builtin_src)
        # 受控前缀兜底：处理“浅沼小姐想要回家！F5全屏、Shift…”这类标题后附按键说明
        for k, eid in gi_der["title_map"].items():
            if len(k) >= 5 and t_nk.startswith(k) and t_nk != k:
                tail = t_nk[len(k):]
                if any(w in tail for w in ("f5", "shift", "简体", "汉化", "ver", "版本")) or tail.isdigit():
                    e = _gameinfo_entry(gi, gi_der, eid)
                    if e:
                        return e["desc"].strip(), fmt_src(e.get("author"), e.get("year"), builtin_src)

    # 3) 内置 1828 款大库：rmdb.json（i 索引归一化精确命中，绝不做模糊猜配防止张冠李戴）
    if isinstance(rmdb, dict):
        idx = rmdb.get("i") or {}
        rows = rmdb.get("g") or []
        for k in all_keys:
            if k in idx:
                ri = idx[k]
                if isinstance(ri, int) and 0 <= ri < len(rows):
                    row = rows[ri]
                    if len(row) >= 3 and row[2] and row[2].strip():
                        author = row[3] if len(row) > 3 else ""
                        year = row[4] if len(row) > 4 else ""
                        return row[2].strip(), fmt_src(author, year, tr("RMDB 简介库", "RMDB Library"))

    return tr("暂无简介。可编辑 apps/pocketrm/assets/gameinfo.json 补充。",
              "No description yet. Edit assets/gameinfo.json to add one."), tr("未收录", "Unlisted")


def bottom_screen(games, sel=0, screen="info", notice=""):
    if screen == "settings":
        return settings_screen(games, sel)
    c = Canvas()
    c.checker(0, 0, W, H)
    g = games[sel] if games else {"title": "—", "rgss": 3, "card": 2, "size": 0,
                                  "path": "", "saves": 0, "save_last": 0,
                                  "rtp": False, "cover": "", "cache": ""}
    c.rect(0, 0, W, 42, (15, 18, 21))
    c.rect(0, 41, W, 1, LINE)
    c.text(12, 9, tr("游戏信息", "Game Info"), 12, ACC)
    c.text_right(W - 12, 9, tr("第 %d 个 / 共 %d 个", "#%d / %d") % (sel + 1 if games else 0, len(games)), 12, DIM)

    eng_lbl = g.get("engine_label") or ENGINE.get(g["rgss"], tr("未知引擎", "Unknown Engine"))
    if _CUR_LANG == "en":
        eng_lbl = eng_lbl.replace("未知引擎（非标准RGSS）", "Unknown Engine (Non-RGSS)").replace("（非RGSS）", " (Non-RGSS)")
    c.text(12, 48, c.ellipsis(g["title"], W - 24, 24), 24, TXT)
    c.text(12, 100, c.ellipsis("%s · %s · %s" % (eng_lbl, card_label(g["card"]), human(g["size"])), W - 24, 12), 12, DIM)
    c.text(12, 128, c.ellipsis(g["path"], W - 24, 12), 12, FAINT)

    desc, src = desc_for(g)
    c.rect(12, 158, W - 24, 150, PANEL)
    c.frame(12, 158, W - 24, 150, LINE, 1)
    y = 163
    for ln in c.wrap(desc, W - 44, 12)[:4]:
        c.text(22, y, ln, 12, TXT)
        y += 26
    c.text_right(W - 22, 278, c.ellipsis(src, 320, 12), 12, FAINT)

    # 数据行
    last = time.strftime("%m-%d %H:%M", time.localtime(g["save_last"])) if g["save_last"] else "—"
    rg = g.get("rgss")
    if rg in (1, 2, 3):
        eng = {1: "XP", 2: "VX", 3: "VX Ace"}[rg]
        rtp_txt = tr("%s 已就位", "%s RTP ready") % eng if g["rtp"] \
            else tr("缺少 %s 资源 · 设置内在线安装", "Missing %s RTP · install in Settings") % eng
    else:
        rtp_txt = tr("非RGSS/无需RTP", "Non-RGSS (no RTP)") if g.get("engine_key") in ("MV", "MZ") else tr("未识别", "Unknown")
    rows = [(tr("存档", "Saves"), tr("%d 个 · %s", "%d · %s") % (g["saves"], last) if g["saves"] else tr("无存档", "No saves")),
            ("RTP", rtp_txt)]
    y = 316
    for i, (k, v) in enumerate(rows):
        x = 12 + (i % 2) * 312
        c.text(x, y, k, 12, FAINT)
        col = TXT
        if k == "RTP" and rg in (1, 2, 3):
            col = GRN if g["rtp"] else ORG  # 缺 RTP 用警示橙，引导去设置内在线安装
        c.text(x + 74, y, c.ellipsis(v, 232, 12), 12, col)

    # 体检行（2x2 网格，给 2 倍字留出高度）
    evid = g.get("engine_evidence") or tr("未找到明确特征", "No clear signature found")
    if _CUR_LANG == "en":
        evid = evid.replace("未找到明确RGSS特征", "No clear RGSS signature")
    items = [(GRN if g["cover"] else ORG,
              tr("封面", "Cover"), os.path.basename(g["cover"]) if g["cover"] else tr("缺，首次运行抓真实标题图", "Missing; captured on 1st launch")),
             (GRN if os.path.isdir(g["cache"]) else ORG,
              tr("缓存", "Cache"), tr("已解包", "Unpacked") if os.path.isdir(g["cache"]) else tr("首次启动时解包", "Unpacked on first launch")),
             (GRN, tr("字体", "Fonts"), tr("内置兜底+游戏字体", "Built-in+game fonts")),
             (ACC if g.get("engine_evidence") else ORG,
              tr("判据", "Engine"), evid)]
    for i, (color, k, v) in enumerate(items):
        cx = 12 + (i % 2) * 312
        cy = 348 + (i // 2) * 30
        c.rect(cx, cy + 9, 8, 8, color)
        c.text(cx + 14, cy, k, 12, TXT)
        c.text(cx + 86, cy, c.ellipsis(v, 216, 12), 12, DIM)

    if notice:
        c.rect(12, 384, W - 24, 38, (72, 26, 22))
        c.frame(12, 384, W - 24, 38, ORG, 1)
        c.text(22, 391, c.ellipsis(notice, W - 44, 12), 12, ORG)
    key_bar(c, [("A", tr("启动", "Launch")), ("Y", tr("设置", "Settings")), ("X", tr("筛选", "Filter")),
                ("B", tr("返回", "Back")), ("START", tr("退出", "Exit"))])
    return c


# ---------------- 启动器界面字体（与游戏字体解耦） ----------------
_FONT_LIST_CACHE = {"t": 0.0, "list": []}
_FONT_MAGIC = (b"\x00\x01\x00\x00", b"OTTO", b"ttcf", b"true", b"typ1")
_FONT_README = "放字体说明-README.txt"


def _custom_font_dirs():
    """两张卡各自的自定义字体目录：(路径, 排序用卡号)。兼容 fonts 与 Fonts 两种大小写。"""
    dirs = []
    seen = set()
    for idx, root in enumerate(ROOTS):
        for sub in ("fonts", "Fonts"):
            p = os.path.join(root, sub)
            key = os.path.normcase(os.path.normpath(p))
            if key not in seen:
                seen.add(key)
                dirs.append((p, idx + 1))
    return dirs


def ensure_user_font_dirs():
    """自动创建卡1/卡2的 roms/rpgss/fonts 目录并写入说明文件（已存在则不覆盖）。"""
    created = []
    for root in ROOTS:
        d = os.path.join(root, "fonts")
        try:
            os.makedirs(d, exist_ok=True)
            rp = os.path.join(d, _FONT_README)
            if not os.path.isfile(rp):
                with open(rp, "w", encoding="utf-8") as fh:
                    fh.write(
                        "把 .ttf / .otf 字体文件复制到本目录，打开 PocketRM 启动器设置页会自动扫描，\n"
                        "或点「扫描新字体」立即识别，再在「启动器字体」一项切换即可（只影响启动器，不影响游戏字体）。\n\n"
                        "Drop .ttf / .otf font files here. Open PocketRM Settings (or press A on Scan Fonts)\n"
                        "to detect them, then pick one under Launcher Font. Only affects the launcher UI.\n"
                    )
            created.append(d)
        except OSError:
            pass
    return created


def _probe_font_file(path):
    """用文件魔数初筛 + TTF_OpenFont 实开验证，返回 (family, has_cjk) 或 None（坏字体）。"""
    try:
        with open(path, "rb") as fh:
            head = fh.read(4)
        if head not in _FONT_MAGIC:
            return None
        f = _ttf.TTF_OpenFont(path.encode("utf-8"), 18)
        if not f:
            return None
        try:
            fam = ""
            if hasattr(_ttf, "TTF_FontFaceFamilyName"):
                raw = _ttf.TTF_FontFaceFamilyName(f)
                if raw:
                    fam = raw.decode("utf-8", "replace") if isinstance(raw, bytes) else str(raw)
            cjk = bool(_ttf.TTF_GlyphIsProvided(f, 20013)) if hasattr(_ttf, "TTF_GlyphIsProvided") else True
        finally:
            if hasattr(_ttf, "TTF_CloseFont"):
                _ttf.TTF_CloseFont(f)
        return (fam.strip() or os.path.splitext(os.path.basename(path))[0], cjk)
    except Exception:
        return None


def list_launcher_fonts(force=False):
    """启动器候选字体：内置思源黑体优先 → 卡1/卡2 fonts 目录 → 原像素体 → 系统字体（上限 80）。"""
    now = time.monotonic()
    if not force and _FONT_LIST_CACHE["list"] and now - _FONT_LIST_CACHE["t"] < 5.0:
        return _FONT_LIST_CACHE["list"]
    out = []
    seen = set()

    def add(path, kind, src_zh, src_en, fixed_label=None):
        key = os.path.normcase(os.path.realpath(path))
        if key in seen or not os.path.isfile(path):
            return False
        if not path.lower().endswith((".ttf", ".otf")):
            return False
        probed = _probe_font_file(path)
        if probed is None:
            return False
        seen.add(key)
        fam, cjk = probed
        lbl = fixed_label or fam
        if not cjk:
            lbl += tr("·无中文", " (no CJK)")
        out.append({
            "file": os.path.basename(path), "path": path, "kind": kind,
            "label": lbl, "src": tr(src_zh, src_en), "cjk": cjk,
        })
        return True

    # 1) 内置默认：清晰非像素黑体
    add(DEFAULT_UI_FONT, "builtin", "内置", "Built-in",
        fixed_label=tr("思源黑体 Medium", "Noto Sans SC Medium"))
    # 2) 用户自定义目录
    for d, card_no in _custom_font_dirs():
        if not os.path.isdir(d):
            continue
        try:
            names = sorted(os.listdir(d))[:200]
        except OSError:
            continue
        for fn in names:
            add(os.path.join(d, fn), "custom", "卡%d字体目录" % card_no, "Card %d fonts" % card_no)
    # 3) 原像素体（用户可手动切回）
    add(FONT_PATH, "pixel", "像素体", "Pixel")
    # 4) 系统字体兜底
    sys_added = 0
    for sroot in ("/usr/share/fonts",):
        if not os.path.isdir(sroot):
            continue
        for r, _ds, files in os.walk(sroot):
            for fn in sorted(files):
                if sys_added >= 80:
                    break
                if add(os.path.join(r, fn), "system", "系统", "System"):
                    sys_added += 1
    _FONT_LIST_CACHE["t"] = now
    _FONT_LIST_CACHE["list"] = out
    return out


def set_ui_font_path(path):
    """试开验证后切换启动器字体，并释放旧文字纹理缓存触发重绘；失败保持原字体不变。"""
    global _UI_FONT_PATH
    if not path or not os.path.isfile(path):
        return False
    probe = _ttf.TTF_OpenFont(path.encode("utf-8"), 18)
    if not probe:
        return False
    if hasattr(_ttf, "TTF_CloseFont"):
        _ttf.TTF_CloseFont(probe)
    _UI_FONT_PATH = path
    for ts in list(Canvas._textsurf.values()):
        try:
            _sdl.SDL_FreeSurface(ts)
        except Exception:
            pass
    Canvas._textsurf.clear()
    return True


def apply_launcher_font(saved_name):
    """按 settings.json 中的字体文件名恢复启动器字体；找不到/打不开回退内置默认。返回生效文件名。"""
    fonts = list_launcher_fonts(force=True)
    target = None
    if saved_name:
        low = saved_name.lower()
        for f in fonts:
            if f["file"].lower() == low:
                if set_ui_font_path(f["path"]):
                    return f["file"]
                break
    for f in fonts:
        if set_ui_font_path(f["path"]):
            return f["file"]
    if set_ui_font_path(FONT_PATH):
        return os.path.basename(FONT_PATH)
    return saved_name or ""


def launcher_font_value(saved_name):
    cur_base = os.path.basename(_UI_FONT_PATH or "")
    for f in list_launcher_fonts():
        if f["file"] == cur_base or (saved_name and f["file"] == saved_name):
            return f["label"]
    return saved_name or os.path.splitext(cur_base)[0] or tr("默认", "Default")


SETTINGS_PATH = "/data/store/apps/pocketrm/settings.json"
DEFAULT_SETTINGS = {
    "language": "zh",
    "launcher_font": "",
    "scale_mode": "nearest",
    "font_scale": 1.25,
    "brightness": 60,
    "fps_limit": 60,
    "save_backup": True,
}


def has_explicit_language():
    """判断 settings.json 是否已显式记录过合法语言（用于首次启动语言选择）。"""
    try:
        d = json.load(open(SETTINGS_PATH, encoding="utf-8"))
        return isinstance(d, dict) and d.get("language") in ("zh", "en")
    except Exception:
        return False


def load_settings():
    cfg = dict(DEFAULT_SETTINGS)
    try:
        d = json.load(open(SETTINGS_PATH, encoding="utf-8"))
        if isinstance(d, dict):
            for k in cfg:
                if k in d and (type(d[k]) is type(cfg[k]) or (k == "font_scale" and isinstance(d[k], (int, float)))):
                    cfg[k] = d[k]
    except Exception:
        pass
    if cfg["language"] not in ("zh", "en"):
        cfg["language"] = "zh"
    if cfg["scale_mode"] not in ("nearest", "smooth"):
        cfg["scale_mode"] = "nearest"
    try:
        fs = float(cfg.get("font_scale", 1.25))
        cfg["font_scale"] = min(FONT_SCALE_CHOICES, key=lambda x: abs(x - fs))
    except Exception:
        cfg["font_scale"] = 1.25
    cfg["brightness"] = max(20, min(100, int(cfg["brightness"])))
    if cfg["fps_limit"] not in (30, 60):
        cfg["fps_limit"] = 60
    set_cur_lang(cfg["language"])
    try:
        cfg["launcher_font"] = apply_launcher_font(cfg.get("launcher_font", ""))
    except Exception:
        pass
    return cfg


def save_settings(cfg):
    try:
        tmp = SETTINGS_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh, ensure_ascii=False, indent=2)
        os.replace(tmp, SETTINGS_PATH)
        return True
    except Exception as e:
        print("pocketrm: save settings failed: %s" % e, file=sys.stderr)
        return False


# 设置页布局常量（12 行，顺序与 SETTINGS_KEYS 一一对应），绘制与触摸热区共用
SET_Y0, SET_ROW_H, SET_ROW_STEP = 44, 24, 28
FONT_SCALE_CHOICES = (1.0, 1.25, 1.33, 1.5)
SETTINGS_KEYS = ("language", "rescan", "scale_mode", "font_scale", "ui_font", "ui_font_scan",
                 "brightness", "fps_limit", "save_backup", "clear_thumb", "rtp_install", "diag")
SET_ADJUSTABLE_ROWS = tuple(i for i, k in enumerate(SETTINGS_KEYS) if k in (
    "language", "scale_mode", "font_scale", "ui_font", "brightness", "fps_limit", "save_backup"))


def settings_rows(cfg, thumb_count=0):
    lang_val = "中文" if cfg.get("language", "zh") == "zh" else "English"
    rows_by_key = {
        "language": (tr("语言", "Language"), lang_val, tr("A / ← → 切换", "A / ← →")),
        "rescan": (tr("扫描目录", "Scan Library"), tr("卡1 + 卡2 · rpgss", "Card 1 + 2 · rpgss"), tr("A 重扫", "A: Rescan")),
        "scale_mode": (tr("画面缩放", "Scale Mode"), tr("最近邻（锐利）", "Nearest (Sharp)") if cfg["scale_mode"] == "nearest" else tr("线性（平滑）", "Linear (Smooth)"), tr("A 切换", "A: Toggle")),
        "font_scale": (tr("游戏字号", "Game Font Scale"), font_scale_label(cfg.get("font_scale", 1.25)), tr("A / ← → 切换", "A / ← →")),
        "ui_font": (tr("启动器字体", "Launcher Font"), launcher_font_value(cfg.get("launcher_font", "")), tr("A / ← → 切换", "A / ← →")),
        "ui_font_scan": (tr("扫描新字体", "Scan Fonts"), tr("fonts 目录放 ttf/otf", "Drop ttf/otf in fonts"), tr("A 执行", "A: Run")),
        "brightness": (tr("下屏亮度", "Bottom Bright."), "%d%%" % cfg["brightness"], tr("← → 或 A", "← → or A")),
        "fps_limit": (tr("上屏帧率上限", "Top FPS Limit"), "%d FPS" % cfg["fps_limit"], tr("A 切换", "A: Toggle")),
        "save_backup": (tr("存档自动备份", "Save Backup"), tr("开 · 启动前", "On · Pre-launch") if cfg["save_backup"] else tr("关", "Off"), tr("A 切换", "A: Toggle")),
        "clear_thumb": (tr("清理缩略图缓存", "Clear Thumb Cache"), tr("内存中 %d 张封面", "%d covers cached") % thumb_count, tr("A 执行", "A: Run")),
        "rtp_install": (tr("在线安装 RTP", "Online RTP Install"), rtp_settings_value(), tr("A 进入", "A: Open")),
        "diag": (tr("生成诊断包", "Diagnostics Zip"), tr("日志 + 配置 + 体检", "Logs + config + info"), tr("A 执行", "A: Run")),
    }
    return [rows_by_key[k] for k in SETTINGS_KEYS]


def font_scale_label(val):
    v = float(val)
    pct = "%d%%" % round(v * 100)
    tags = {
        1.0: tr("原始", "Original"),
        1.25: tr("适中", "Medium"),
        1.33: tr("大字", "Large"),
        1.5: tr("特大", "Extra Large"),
    }
    tag = tags.get(min(FONT_SCALE_CHOICES, key=lambda x: abs(x - v)), "")
    return "%s · %s" % (pct, tag) if tag else pct


def make_diag_bundle(games, cfg):
    out_dir = "/run/sd2" if (os.path.isdir("/run/sd2") and os.access("/run/sd2", os.W_OK)) else "/data"
    name = "pocketrm-diag-%s.zip" % time.strftime("%Y%m%d-%H%M%S")
    dst = os.path.join(out_dir, name)
    with zipfile.ZipFile(dst, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("settings.json", json.dumps(cfg, ensure_ascii=False, indent=2))
        zf.writestr("games.json", json.dumps(games, ensure_ascii=False, indent=1)[:400000])
        for p, arc in (("/data/roms/rpgss/.pocketrm-launch.log", "pocketrm-launch.log"),
                       (os.path.join(os.path.dirname(SETTINGS_PATH), "launch-game.sh"), "launch-game.sh"),
                       (os.path.join(os.path.dirname(SETTINGS_PATH), "VERSION"), "VERSION")):
            try:
                data = open(p, "rb").read()[-131072:]
                zf.writestr(arc, data)
            except Exception:
                pass
        # include latest logs from up to 6 save dirs
        added = 0
        for base in ("/run/sd2/roms/savestates/rpgss", "/data/roms/savestates/rpgss"):
            for sub in sorted(glob.glob(os.path.join(base, "*", "logs", "session.log")),
                              key=lambda p: os.path.getmtime(p) if os.path.exists(p) else 0, reverse=True)[:6]:
                try:
                    rel = os.path.basename(os.path.dirname(os.path.dirname(sub)))
                    zf.writestr("logs/%s_session.log" % rel[:40], open(sub, "rb").read()[-65536:])
                    added += 1
                except Exception:
                    pass
    return dst


def settings_screen(games=None, sel=0, set_sel=0, cfg=None, msg="", thumb_count=0):
    if cfg is None:
        cfg = DEFAULT_SETTINGS
    c = Canvas()
    c.checker(0, 0, W, H)
    c.rect(0, 0, W, 42, (15, 18, 21))
    c.rect(0, 41, W, 1, LINE)
    rows = settings_rows(cfg, thumb_count)
    c.text(12, 9, tr("设置", "Settings"), 12, ACC)
    c.text_right(W - 12, 9, tr("第 %d / %d 项", "Item %d / %d") % (set_sel + 1, len(rows)), 12, DIM)
    y = SET_Y0
    for i, (k, v, hint) in enumerate(rows):
        is_sel = (i == set_sel)
        c.rect(10, y, W - 20, SET_ROW_H, (38, 32, 16) if is_sel else PANEL)
        c.frame(10, y, W - 20, SET_ROW_H, ACC if is_sel else LINE, 1)
        c.text(20, y + 3, c.ellipsis(k, 222, 12), 12, ACC if is_sel else TXT)
        # 值列从 x=252 起；最大宽度按右侧 hint 实际宽度（已是放大后的尺寸）动态扣除
        hint_w = c.text_size(hint, 12)[0] if hint else 0
        max_vw = max(40, (W - 20) - 252 - hint_w - 12)
        c.text(252, y + 3, c.ellipsis(v, max_vw, 12), 12, TXT if is_sel else DIM)
        if hint:
            c.text_right(W - 20, y + 3, hint, 12, DIM)
        y += SET_ROW_STEP
    if msg:
        c.rect(12, 386, W - 24, 34, (20, 30, 22))
        c.frame(12, 386, W - 24, 34, GRN, 1)
        yy = 388
        for ln in c.wrap(msg, W - 44, 12)[:2]:
            c.text(22, yy, ln, 12, GRN)
            yy += 15
    elif 0 <= set_sel < len(SETTINGS_KEYS) and SETTINGS_KEYS[set_sel] == "ui_font":
        pv = tr("预览：", "Preview: ") + "永冻之壳 The Shell · 化鬼 0123"
        c.rect(12, 386, W - 24, 34, (22, 26, 32))
        c.frame(12, 386, W - 24, 34, LINE, 1)
        c.text(22, 393, c.ellipsis(pv, W - 44, 12), 12, TXT)
    key_bar(c, [("A", tr("确认", "Confirm")), ("B", tr("返回", "Back")), ("START", tr("保存退出", "Save & Exit"))])
    return c


def rtp_screen(rtp_sel=0):
    """在线安装 RTP 子页（下屏）：三套官方包状态 + 下载进度 + 结果消息。"""
    c = Canvas()
    c.checker(0, 0, W, H)
    c.rect(0, 0, W, 42, (15, 18, 21))
    c.rect(0, 41, W, 1, LINE)
    c.text(12, 9, tr("在线安装 RTP", "Online RTP Install"), 12, ACC)
    c.text_right(W - 12, 9, tr("官方素材包 · GitHub Release", "Official packs · GitHub Release"), 12, DIM)
    c.text(12, 48, tr("缺少 RTP 的游戏会报 ENOENT；安装后无需重启启动器，下次启动游戏即生效。",
                      "Games missing RTP fail with ENOENT; packs apply on next game launch."), 12, FAINT)
    job = RTP_JOB
    y = RTP_ROW_Y0
    for i, (eng, lbl, size, _sha) in enumerate(RTP_PACKS):
        sel = (i == rtp_sel)
        c.rect(10, y, W - 20, RTP_ROW_H, (38, 32, 16) if sel else PANEL)
        c.frame(10, y, W - 20, RTP_ROW_H, ACC if sel else LINE, 1)
        c.text(20, y + 5, c.ellipsis("%s · %s" % (eng, lbl), 440, 12), 12, ACC if sel else TXT)
        c.text_right(W - 20, y + 5, size, 12, DIM)
        if job["state"] == "running" and job["eng"] == eng:
            st = tr("下载中 %d%%（按 B 返回后后台继续）", "Downloading %d%% (B to leave; continues in background)") % job["pct"]
            col = ACC
        elif job["state"] == "error" and job["eng"] == eng:
            st = job["msg"]
            col = RED
        elif rtp_dir_ok(eng):
            st = tr("已就位 · 按 A 重新下载覆盖", "Installed · press A to re-download")
            col = GRN
        else:
            st = tr("未安装 · 按 A 下载并自动解压", "Not installed · press A to download & unpack")
            col = ORG
        c.text(20, y + 27, c.ellipsis(st, W - 44, 12), 12, col)
        y += RTP_ROW_STEP
    # 底部状态/进度面板
    c.rect(12, 298, W - 24, 64, PANEL)
    c.frame(12, 298, W - 24, 64, LINE, 1)
    if job["state"] == "running":
        c.text(22, 304, tr("正在下载 %s …", "Downloading %s …") % job["eng"], 12, ACC)
        got_mb = job["got"] / (1024 * 1024)
        tot_mb = job["total"] / (1024 * 1024)
        c.text_right(W - 22, 304, "%.1f / %.1f MB" % (got_mb, tot_mb) if tot_mb else "%.1f MB" % got_mb, 12, DIM)
        c.rect(22, 334, W - 44, 12, (30, 34, 38))
        c.rect(22, 334, max(2, (W - 44) * job["pct"] // 100), 12, ACC)
    elif job["msg"]:
        col = GRN if job["state"] == "done" else RED
        yy = 304
        for ln in c.wrap(job["msg"], W - 44, 12)[:2]:
            c.text(22, yy, ln, 12, col)
            yy += 26
    else:
        c.text(22, 304, tr("安装目标：%s", "Install target: %s") % rtp_install_root(), 12, DIM)
        c.text(22, 328, tr("需联网；下载后自动校验 SHA256 并解压，失败自动换加速镜像。",
                           "Network required; SHA256 verified, unpacked automatically; mirrors tried on failure."), 12, DIM)
    key_bar(c, [("A", tr("安装 / 重装", "Install")), ("B", tr("返回", "Back")), ("START", tr("保存退出", "Save & Exit"))])
    return c


def langpick_screens(lang_sel=0):
    """首次启动语言选择页（参考 easyrpg 双屏引导）：上下+A 选择，下屏触摸可选并确认。"""
    opts = [("中文", "Simplified Chinese", "zh"), ("English", "英文 / English", "en")]
    # ---- 上屏 ----
    t = Canvas()
    t.checker(0, 0, W, H)
    t.rect(0, 0, W, 44, (15, 18, 21))
    t.rect(0, 43, W, 1, LINE)
    t.frame(10, 5, 152, 34, ACC, 2)
    t.text(20, 11, "PocketRM", 12, ACC)
    t.text_right(W - 12, 11, "Language Setup", 12, DIM)
    t_title = t.ellipsis("选择语言 / Language", W - 32, 24)
    t.text_center(W // 2, 50, t_title, 24, TXT)
    th = t.text_size(t_title, 24)[1]
    t_sub = t.ellipsis("欢迎使用 PocketRM · Welcome to PocketRM", W - 24, 12)
    sy = 50 + th + 2
    t.text_center(W // 2, sy, t_sub, 12, DIM)
    sh = t.text_size(t_sub, 12)[1]
    for i, (name, sub, code) in enumerate(opts):
        x0 = 34 + i * 294
        y0 = max(142, sy + sh + 8)
        cw, ch = 278, max(200, 386 - y0)
        on = (i == lang_sel)
        t.rect(x0, y0, cw, ch, (38, 32, 16) if on else PANEL)
        t.frame(x0, y0, cw, ch, ACC if on else LINE, 3 if on else 1)
        t.text_center(x0 + cw // 2, y0 + 14, t.ellipsis(name, cw - 16, 32), 32, ACC if on else TXT)
        t.text_center(x0 + cw // 2, y0 + 100, t.ellipsis(sub, cw - 16, 12), 12, DIM)
        t.text_center(x0 + cw // 2, y0 + 152,
                      t.ellipsis(("● 已选中 / Selected") if on else "○ 待选择 / Select", cw - 16, 12), 12, ACC if on else FAINT)
    t.text_center(W // 2, 392, t.ellipsis("↑↓ / ←→  切换 Switch     A  确认 Confirm", W - 24, 12), 12, DIM)
    return t


def langpick_bottom_screen(lang_sel=0):
    opts = [("中文", "简体中文界面", "zh"), ("English", "English user interface", "en")]
    b = Canvas()
    b.checker(0, 0, W, H)
    b.rect(0, 0, W, 42, (15, 18, 21))
    b.rect(0, 41, W, 1, LINE)
    b.text(12, 9, "首次启动 · First Launch", 12, ACC)
    b.text_right(W - 12, 9, "PocketRM", 12, DIM)
    y = 56
    for i, (name, sub, code) in enumerate(opts):
        on = (i == lang_sel)
        b.rect(14, y, W - 28, 58, (38, 32, 16) if on else PANEL)
        b.frame(14, y, W - 28, 58, ACC if on else LINE, 2 if on else 1)
        b.text(30, y + 15, ("● " if on else "○ ") + name, 12, ACC if on else TXT)
        b.text_right(W - 32, y + 15, sub, 12, DIM)
        y += 70
    b.rect(14, 198, W - 28, 222, PANEL)
    b.frame(14, 198, W - 28, 222, LINE, 1)
    for j, ln in enumerate([
            "使用方向键选择语言，按 A 确认。",
            "Use arrow keys to choose and press A to confirm.",
            "",
            "之后可在「设置」第 1 行随时切换。",
            "You can change it anytime in Settings.",
    ]):
        b.text(26, 214 + j * 36, b.ellipsis(ln, W - 56, 12) if ln else "", 12, TXT if ln else DIM)
    key_bar(b, [("A", "确认 / Select")])
    return b


KEY_BAR_H = 54


def _key_bar_layout(c, items):
    """按键条绘制与触摸热区共用同一布局：返回 (badge列表, rects, item_spans)"""
    laid = []
    sum_item = 0
    for k, label in items:
        kw, kh = c.text_size(k, 12)
        lw, lh = c.text_size(label, 12)
        bw, bh = max(30, kw + 16), kh + 10
        iw = bw + 8 + lw
        laid.append((k, label, kw, kh, lw, lh, bw, bh, iw))
        sum_item += iw
    n = len(laid)
    gap = 22
    if n > 1 and sum_item + gap * (n - 1) > W - 20:
        gap = max(8, (W - 20 - sum_item) // (n - 1))
    cy = H - KEY_BAR_H // 2
    x = 10
    badges, rects = [], []
    for idx, (k, label, kw, kh, lw, lh, bw, bh, iw) in enumerate(laid):
        by = cy - bh // 2
        badges.append((x, by, bw, bh, kw, kh, k, label, lw, lh, cy))
        rects.append((x - 4, x + iw + (gap // 2 if idx < n - 1 else 6), label))
        x += iw + gap
    return badges, rects


def key_bar_rects(c, items):
    """与 key_bar 绘制同一坐标计算触摸热区：返回 [(x0, x1, label), ...]"""
    return _key_bar_layout(c, items)[1]


def key_bar(c, items):
    c.rect(0, H - KEY_BAR_H, W, KEY_BAR_H, (15, 18, 21))
    c.rect(0, H - KEY_BAR_H, W, 1, LINE)
    badges, _ = _key_bar_layout(c, items)
    for x, by, bw, bh, kw, kh, k, label, lw, lh, cy in badges:
        c.rect(x, by, bw, bh, (232, 234, 234))
        c.text(x + (bw - kw) // 2, cy - kh // 2 - 1, k, 12, (16, 18, 20))
        c.text(x + bw + 8, cy - lh // 2, label, 12, DIM)


APP_DIR = os.path.dirname(os.path.abspath(__file__))
LAUNCH = os.path.join(APP_DIR, "..", "launch-game.sh")
# 按钮序号对应手柄映射（leftshoulder:b4, rightshoulder:b5）
BTN_A, BTN_B = 1, 0
BTN_X, BTN_Y = 2, 3
BTN_L1, BTN_R1 = 4, 5
BTN_SELECT, BTN_START = 8, 9
BTN_UP, BTN_DOWN, BTN_LEFT, BTN_RIGHT = 13, 14, 15, 16
# 注意：joy 按钮 10 是 F 键（内核码 316），在启动器内不作为退出键，按下忽略。
COLS, ROWS = 4, 2
PER_PAGE = COLS * ROWS
FILTERS = ("全部", "卡1", "卡2")


# Linux evdev 键盘键码 -> 启动器动作（SDL dummy 视频驱动不接键盘事件泵时的键盘回退，不 grab 设备）
EVDEV_KEY_ACTIONS = {
    28: "a", 96: "a",           # KEY_ENTER / KEY_KPENTER
    1: "b", 14: "b",            # KEY_ESC / KEY_BACKSPACE
    31: "start",                # KEY_S
    21: "y",                    # KEY_Y
    45: "x",                    # KEY_X
    16: "page_prev",            # KEY_Q → 左翻页（键盘调试）
    18: "page_next",            # KEY_E → 右翻页（键盘调试）
    103: "up", 108: "down", 105: "left", 106: "right",
}


class KeyboardEvdev:
    """直接非阻塞读取 /dev/input/event* 的键盘按键（兼容 QEMU 与无窗口 SDL dummy 模式）。"""

    def __init__(self):
        self.fds = []
        for i in range(12):
            p = "/dev/input/event%d" % i
            try:
                fd = os.open(p, os.O_RDONLY | os.O_NONBLOCK)
                self.fds.append(fd)
            except OSError:
                pass

    def poll(self):
        acts = []
        for fd in self.fds:
            while True:
                try:
                    data = os.read(fd, 24 * 16)
                except OSError:
                    break
                if not data or len(data) < 24:
                    break
                for off in range(0, len(data) - 23, 24):
                    _, _, typ, code, val = struct.unpack_from("<qqHHi", data, off)
                    if typ == 1 and val == 1 and code in EVDEV_KEY_ACTIONS:
                        acts.append(EVDEV_KEY_ACTIONS[code])
                if len(data) < 24 * 16:
                    break
        return acts

    def close(self):
        for fd in self.fds:
            try:
                os.close(fd)
            except OSError:
                pass
        self.fds = []


def open_joystick():
    _sdl.SDL_NumJoysticks.restype = ctypes.c_int
    _sdl.SDL_JoystickOpen.restype = ctypes.c_void_p
    _sdl.SDL_JoystickOpen.argtypes = [ctypes.c_int]
    _sdl.SDL_JoystickGetButton.restype = ctypes.c_uint8
    _sdl.SDL_JoystickGetButton.argtypes = [ctypes.c_void_p, ctypes.c_int]
    _sdl.SDL_JoystickGetAxis.restype = ctypes.c_int16
    _sdl.SDL_JoystickGetAxis.argtypes = [ctypes.c_void_p, ctypes.c_int]
    joy = _sdl.SDL_JoystickOpen(0)
    if joy:
        return joy
    for i in range(_sdl.SDL_NumJoysticks()):
        joy = _sdl.SDL_JoystickOpen(i)
        if joy:
            return joy
    return None


STATUS_FILE = "/data/roms/rpgss/.pocketrm-exit.status"
LAST_LAUNCH_NOTICE = ""


def _read_launch_failure(rc):
    """从 .pocketrm-exit.status 提炼一行短原因给下屏提示条显示。"""
    reason = ""
    try:
        txt = open(STATUS_FILE, encoding="utf-8", errors="replace").read()
        for ln in txt.splitlines():
            if ln.startswith("reason="):
                reason = ln[len("reason="):].strip()
                break
    except OSError:
        pass
    if not reason:
        reason = tr("游戏启动失败或异常退出（rc=%s）", "Game failed to start or exited abnormally (rc=%s)") % rc
    return tr("启动失败: %s", "Launch failed: %s") % reason


def launch_game(path):
    """交出 DRM：停桥接 → 干净环境跑 launch-game.sh → 回来由调用方重开双屏。

    注意必须去掉 picker 自己进程里设置的 SDL_VIDEODRIVER=dummy（picker 为内存绘图设的），
    否则子进程继承后被强制走 dummy 视频驱动、OpenGL 建窗必败。
    返回 True 表示正常收尾（含 F+Start 退出），False 表示异常/启动失败并写入 LAST_LAUNCH_NOTICE。
    """
    global LAST_LAUNCH_NOTICE
    LAST_LAUNCH_NOTICE = ""
    print("pocketrm: 启动 %s" % path, file=sys.stderr)
    env = dict(os.environ)
    env.pop("SDL_VIDEODRIVER", None)
    env["SDL_VIDEODRIVER"] = "kmsdrm"
    proc = subprocess.Popen(["/bin/bash", os.path.abspath(LAUNCH), path],
                            env=env, start_new_session=True)
    try:
        while True:
            rc = proc.poll()
            if rc is not None:
                break
            # 让出 CPU 的同时让 Python 有机会处理 SIGTERM/SIGINT，若收到退出信号立刻杀整个游戏进程组
            time.sleep(0.1)
    except BaseException:
        try:
            os.killpg(proc.pid, signal.SIGTERM)
        except Exception:
            pass
        try:
            proc.wait(timeout=5)
        except Exception:
            try:
                os.killpg(proc.pid, signal.SIGKILL)
            except Exception:
                pass
        raise
    ok = (rc == 0)
    if not ok or os.path.exists(STATUS_FILE):
        try:
            txt = open(STATUS_FILE, encoding="utf-8", errors="replace").read()
            has_crash = "game_crash" in txt
        except OSError:
            has_crash = False
        if not ok or has_crash:
            LAST_LAUNCH_NOTICE = _read_launch_failure(rc)
    return ok


def run_ui(games):
    bridge = Bridge()
    if not bridge.start():
        return 3

    class _QuitSignal(BaseException):
        pass

    def _on_sig(signum, frame):
        raise _QuitSignal()

    signal.signal(signal.SIGTERM, _on_sig)
    signal.signal(signal.SIGINT, _on_sig)
    try:
        return _run_ui_loop(games, bridge)
    except _QuitSignal:
        bridge.stop()
        return 0
    finally:
        bridge.stop()
        signal.signal(signal.SIGTERM, signal.SIG_DFL)
        signal.signal(signal.SIGINT, signal.SIG_DFL)


# 键盘回退映射（方便调试与虚拟键盘；真机主用手柄）：SDL_Keycode
KEY_ACTIONS = {
    13: "a", 10: "a",              # Return / KP_Enter → 启动/确认
    27: "b", 8: "b",               # Esc / Backspace → 返回（双按退出）
    115: "start",                  # s → 退出（同手柄 START）
    121: "y",                      # y → 设置
    120: "x",                      # x → 筛选
    113: "page_prev",              # q → 上一页（循环）
    101: "page_next",              # e → 下一页（循环）
    1073741906: "up", 1073741905: "down",   # SDLK_UP / SDLK_DOWN
    1073741904: "left", 1073741903: "right", # SDLK_LEFT / SDLK_RIGHT
}


def _run_ui_loop(games, bridge):
    kb = KeyboardEvdev()
    joy = open_joystick()
    if os.environ.get("PKRM_DEBUG") == "1":
        print("pocketrm: joystick=%s" % ("open" if joy else "none"), file=sys.stderr)
    filt = 0
    sel = 0          # 当前筛选下的下标
    page = 0
    cfg = load_settings()
    set_cur_lang(cfg["language"])
    screen = "langpick" if not has_explicit_language() else "grid"  # langpick | grid | settings
    lang_sel = 1 if cfg["language"] == "en" else 0
    set_sel = 0
    set_msg = ""
    rtp_sel = 0
    dirty = True
    prev = [0] * 18
    axis_latch = 0
    b_first = None
    rc = 0
    notice = ""
    notice_until = 0.0

    def shown():
        if filt == 0:
            return games
        return [g for g in games if g["card"] == filt]

    def selected():
        v = shown()
        return v[sel] if v and sel < len(v) else None

    def apply_dim(cv, pct):
        if pct < 100:
            cv.rect(0, 0, W, H, (0, 0, 0), alpha=int(round(255.0 * (100 - pct) / 100.0)))

    def draw():
        nonlocal dirty
        v = shown()
        cur_sel = min(sel, max(0, len(v) - 1))
        cur_notice = notice if time.monotonic() < notice_until else ""
        if screen == "langpick":
            top = langpick_screens(lang_sel)
            bottom = langpick_bottom_screen(lang_sel)
            apply_dim(top, 100)
        else:
            top = top_screen(v, cur_sel, page + 1, filt)
            apply_dim(top, 100)
            if screen == "settings":
                bottom = settings_screen(games, cur_sel, set_sel, cfg, set_msg, len(_SURF_CACHE))
            elif screen == "rtp":
                bottom = rtp_screen(rtp_sel)
            else:
                bottom = bottom_screen(v, cur_sel, notice=cur_notice)
        apply_dim(bottom, cfg.get("brightness", 100))
        bridge.present(top, bottom)
        for cv in (top, bottom):
            try:
                _sdl.SDL_FreeSurface(cv.s)
            except Exception:
                pass
        dirty = False

    def move(delta):
        nonlocal sel, page, dirty
        v = shown()
        if not v:
            return
        sel = (sel + delta) % len(v)
        page = sel // PER_PAGE
        dirty = True

    def turn_page(step):
        """L/R 翻页：页与页首尾相连循环，尽量保持当前页内槽位（末页不足槽位时收拢到最后一个游戏）。"""
        nonlocal sel, page, dirty
        v = shown()
        if not v:
            return
        pages = max(1, (len(v) + PER_PAGE - 1) // PER_PAGE)
        slot = sel % PER_PAGE
        page = (page + step) % pages
        sel = min(page * PER_PAGE + slot, len(v) - 1)
        dirty = True

    def sync_pad():
        """重开桥接后同步当前手柄按键状态，防止按住未松的 A 被当成新按下而连续重开游戏。"""
        nonlocal prev, b_first
        prev = [_sdl.SDL_JoystickGetButton(joy, i) for i in range(18)] if joy else [0] * 18
        b_first = None

    def play_selected():
        nonlocal dirty, notice, notice_until
        g = selected()
        if not g:
            return
        bridge.stop()
        launch_game(g["path"])
        # 回来重开桥接；失败重试一次，仍失败安全退出由 launch.sh 兜底交还菜单，不黑屏死钉
        if not bridge.start() and not bridge.start():
            print("pocketrm: 游戏返回后桥接重开失败，安全退出启动器", file=sys.stderr)
            bridge.stop()
            raise SystemExit(4)
        # 游戏退出后立即刷新当前游戏的存档统计与可能刚抓到的封面
        refresh_game_fields(g)
        if LAST_LAUNCH_NOTICE:
            notice = LAST_LAUNCH_NOTICE
        else:
            rg = g.get("rgss")
            if rg in (1, 2, 3) and not g.get("rtp"):
                eng = {1: "XP", 2: "VX", 3: "VX Ace"}[rg]
                notice = tr("该游戏缺少 %s RTP 素材，画面/音效可能缺失；可在 设置→在线安装 RTP 补齐。",
                            "This game lacks %s RTP; assets may be missing. Install via Settings → Online RTP.") % eng
            else:
                notice = ""
        notice_until = time.monotonic() + (8.0 if notice else 0.0)
        sync_pad()
        dirty = True

    def adjust_setting(row, step):
        nonlocal set_msg
        key = SETTINGS_KEYS[row] if 0 <= row < len(SETTINGS_KEYS) else ""
        msg = ""
        if key == "language":
            cfg["language"] = "en" if cfg["language"] == "zh" else "zh"
            set_cur_lang(cfg["language"])
            msg = tr("界面语言已切换为中文", "Interface language set to English")
        elif key == "scale_mode":
            cfg["scale_mode"] = "smooth" if cfg["scale_mode"] == "nearest" else "nearest"
            msg = tr("画面缩放：%s（下次启动游戏生效）", "Scale mode: %s (applies on next game launch)") % (
                tr("最近邻（锐利）", "Nearest (Sharp)") if cfg["scale_mode"] == "nearest" else tr("线性（平滑）", "Linear (Smooth)"))
        elif key == "font_scale":
            cur = float(cfg.get("font_scale", 1.25))
            idx = min(range(len(FONT_SCALE_CHOICES)), key=lambda i: abs(FONT_SCALE_CHOICES[i] - cur))
            cfg["font_scale"] = FONT_SCALE_CHOICES[(idx + (1 if step >= 0 else -1)) % len(FONT_SCALE_CHOICES)]
            msg = tr("游戏字体大小：%s（下次启动游戏生效；不影响启动器字体）",
                     "Game font scale: %s (next game launch; launcher font unchanged)") % font_scale_label(cfg["font_scale"])
        elif key == "ui_font":
            fonts = list_launcher_fonts()
            if not fonts:
                msg = tr("未找到可用字体", "No fonts found")
            else:
                cur_file = cfg.get("launcher_font", "") or os.path.basename(_UI_FONT_PATH or "")
                idx = next((i for i, f in enumerate(fonts) if f["file"] == cur_file), -1)
                nf = fonts[(idx + (1 if step >= 0 else -1)) % len(fonts)]
                if set_ui_font_path(nf["path"]):
                    cfg["launcher_font"] = nf["file"]
                    msg = tr("启动器字体：%s（%s，仅启动器生效）", "Launcher font: %s (%s, UI only)") % (nf["label"], nf["src"])
                    if not nf["cjk"]:
                        msg = tr("已切换为 %s，但该字体不含中文（中文可能显示方框）", "Switched to %s, but it has no CJK glyphs (Chinese may box)") % nf["label"]
                else:
                    msg = tr("该字体文件无法加载，已保留原字体", "Cannot load this font file; kept previous font")
        elif key == "brightness":
            pct = (int(cfg["brightness"]) - 20 + step * 10) % 90 + 20
            cfg["brightness"] = pct
            msg = tr("下屏亮度已设为 %d%%（仅启动器下屏，退出自动恢复）", "Bottom brightness set to %d%% (launcher only, restored on exit)") % pct
        elif key == "fps_limit":
            cfg["fps_limit"] = 30 if cfg["fps_limit"] == 60 else 60
            msg = tr("上屏帧率上限：%d FPS", "Top screen FPS limit: %d FPS") % cfg["fps_limit"]
        elif key == "save_backup":
            cfg["save_backup"] = not cfg["save_backup"]
            msg = tr("存档自动备份已%s（启动游戏前保留最近 5 份）", "Save auto-backup turned %s (keeps last 5 before launch)") % (
                tr("开启", "ON") if cfg["save_backup"] else tr("关闭", "OFF"))
        ok = save_settings(cfg)
        if not ok:
            msg = tr("设置文件保存失败，请检查存储空间", "Failed to save settings.json; check storage space")
        return msg

    def run_setting(row):
        nonlocal set_msg
        key = SETTINGS_KEYS[row] if 0 <= row < len(SETTINGS_KEYS) else ""
        if row in SET_ADJUSTABLE_ROWS:
            set_msg = adjust_setting(row, 1)
            return
        if key == "rescan":
            new_games = scan()
            games[:] = new_games
            set_msg = tr("已重新扫描游戏目录：共找到 %d 个游戏。", "Library rescanned: found %d games.") % len(games)
            return
        if key == "ui_font_scan":
            ensure_user_font_dirs()
            fonts = list_launcher_fonts(force=True)
            cur_saved = cfg.get("launcher_font", "")
            if cur_saved and not any(f["file"] == cur_saved for f in fonts):
                # 已保存的自定义字体文件被删掉：自动回退默认并更新设置
                cfg["launcher_font"] = apply_launcher_font("")
            custom_n = sum(1 for f in fonts if f["kind"] == "custom")
            save_settings(cfg)
            set_msg = tr("共 %d 个字体（自定义 %d）。字体放卡1/卡2 roms/rpgss/fonts 后按 A 重扫",
                         "%d fonts (%d custom). Put fonts in roms/rpgss/fonts and press A") % (len(fonts), custom_n)
            return
        if key == "clear_thumb":
            cnt = len(_SURF_CACHE)
            _SURF_CACHE.clear()
            set_msg = tr("已清理缩略图缓存（释放 %d 张内存封面缓存；游戏封面原图保留）。",
                         "Thumbnail cache cleared (%d memory-cached covers freed; original cover files kept).") % cnt
            return
        if key == "diag":
            try:
                dst = make_diag_bundle(games, cfg)
                tag = "卡2/" if dst.startswith("/run/sd2/") else "卡1内部存储 /data/"
                if _CUR_LANG == "en":
                    tag = "Card 2/" if dst.startswith("/run/sd2/") else "Internal /data/"
                set_msg = tr("诊断包已生成：%s%s", "Diagnostics zip saved: %s%s") % (tag, os.path.basename(dst))
            except Exception as e:
                set_msg = tr("生成诊断包失败：%s", "Failed to generate diagnostics zip: %s") % e
            return
        set_msg = tr("该项为固定说明，无需修改。", "This item is informational only.")

    def do_action(act):
        nonlocal screen, filt, sel, page, dirty, b_first, set_sel, set_msg, lang_sel, rtp_sel
        if screen == "langpick":
            if act in ("up", "left"):
                lang_sel = (lang_sel - 1) % 2
                dirty = True
            elif act in ("down", "right"):
                lang_sel = (lang_sel + 1) % 2
                dirty = True
            elif act in ("a", "start"):
                cfg["language"] = "zh" if lang_sel == 0 else "en"
                save_settings(cfg)
                set_cur_lang(cfg["language"])
                screen = "grid"
                set_sel = 0
                set_msg = ""
                b_first = None
                dirty = True
            # F/B/Y/X 等在首次语言选择页一律不退出、不跳转，防止未选语言黑屏
            return
        if screen == "rtp":
            if act == "start":
                save_settings(cfg)
                bridge.stop()
                raise SystemExit(rc)
            if act == "b":
                screen = "settings"
                dirty = True
                return
            n_packs = len(RTP_PACKS)
            if act in ("up", "left"):
                rtp_sel = (rtp_sel - 1) % n_packs
                dirty = True
                return
            if act in ("down", "right"):
                rtp_sel = (rtp_sel + 1) % n_packs
                dirty = True
                return
            if act == "a":
                if RTP_JOB["state"] != "running":
                    rtp_start_install(rtp_sel)
                dirty = True
                return
            return
        if screen == "settings":
            if act == "start":
                save_settings(cfg)
                bridge.stop()
                raise SystemExit(rc)
            if act == "b":
                save_settings(cfg)
                screen = "grid"
                dirty = True
                return
            n_rows = len(settings_rows(cfg, len(_SURF_CACHE)))
            if act == "up":
                set_sel = (set_sel - 1) % n_rows
                set_msg = ""
                dirty = True
                return
            if act == "down":
                set_sel = (set_sel + 1) % n_rows
                set_msg = ""
                dirty = True
                return
            if act == "left":
                set_msg = adjust_setting(set_sel, -1) if set_sel in SET_ADJUSTABLE_ROWS else ""
                dirty = True
                return
            if act == "right":
                set_msg = adjust_setting(set_sel, 1) if set_sel in SET_ADJUSTABLE_ROWS else ""
                dirty = True
                return
            if act == "a":
                if 0 <= set_sel < len(SETTINGS_KEYS) and SETTINGS_KEYS[set_sel] == "rtp_install":  # 在线安装 RTP 子页
                    screen = "rtp"
                    rtp_sel = 0
                    set_msg = ""
                else:
                    run_setting(set_sel)
                dirty = True
                return
            return
        if act == "a":
            play_selected()
        elif act == "y":
            try:
                ensure_user_font_dirs()
                list_launcher_fonts(force=True)
            except Exception:
                pass
            screen = "settings"
            set_sel = 0
            set_msg = ""
            dirty = True
        elif act == "x":
            filt = (filt + 1) % len(FILTERS)
            sel, page, dirty = 0, 0, True
        elif act == "start":
            bridge.stop()
            raise SystemExit(rc)
        elif act == "up":
            move(-COLS)
        elif act == "down":
            move(COLS)
        elif act == "left":
            move(-1)
        elif act == "right":
            move(1)
        elif act == "page_prev":
            turn_page(-1)
        elif act == "page_next":
            turn_page(1)
        elif act == "b":
            now = time.monotonic()
            if b_first is not None and now - b_first <= 0.6:
                bridge.stop()
                raise SystemExit(rc)
            b_first = now

    def on_touch():
        """RG DS 只有下屏有触摸：只响应下屏坐标，不再点任意处直接启动游戏。"""
        nonlocal dirty, set_sel, set_msg, lang_sel, rtp_sel
        t = bridge.touch()
        if not t or t[2] != 1:
            return
        x, y = t[0], t[1]
        if screen == "langpick":
            if y >= H - (KEY_BAR_H + 4):
                do_action("a")
                return
            if 56 <= y < 56 + 2 * 70:
                r = (y - 56) // 70
                if r == lang_sel:
                    do_action("a")
                else:
                    lang_sel = r
                    dirty = True
            return
        if screen == "settings":
            rows = settings_rows(cfg, len(_SURF_CACHE))
            if y >= H - (KEY_BAR_H + 4):
                items = [("A", tr("确认", "Confirm")), ("B", tr("返回", "Back")), ("START", tr("保存退出", "Save & Exit"))]
                c = Canvas()
                rects = key_bar_rects(c, items)
                _sdl.SDL_FreeSurface(c.s)
                kmap = {"A": "a", "B": "b", "START": "start"}
                for idx, (x0, x1, _lb) in enumerate(rects):
                    if x0 <= x <= x1:
                        do_action(kmap.get(items[idx][0], "b"))
                        return
                do_action("b")
                return
            n_rows = len(rows)
            if SET_Y0 <= y < SET_Y0 + n_rows * SET_ROW_STEP:
                r = min(n_rows - 1, (y - SET_Y0) // SET_ROW_STEP)
                if r == set_sel:
                    do_action("a")
                else:
                    set_sel = r
                    set_msg = ""
                    dirty = True
            return
        if screen == "rtp":
            if y >= H - (KEY_BAR_H + 4):
                items = [("A", tr("安装", "Install")), ("B", tr("返回", "Back")), ("START", tr("保存退出", "Save & Exit"))]
                c = Canvas()
                rects = key_bar_rects(c, items)
                _sdl.SDL_FreeSurface(c.s)
                kmap = {"A": "a", "B": "b", "START": "start"}
                for idx, (x0, x1, _lb) in enumerate(rects):
                    if x0 <= x <= x1:
                        do_action(kmap.get(items[idx][0], "b"))
                        return
                do_action("b")
                return
            if RTP_ROW_Y0 <= y < RTP_ROW_Y0 + len(RTP_PACKS) * RTP_ROW_STEP:
                r = min(len(RTP_PACKS) - 1, (y - RTP_ROW_Y0) // RTP_ROW_STEP)
                if r == rtp_sel:
                    do_action("a")
                else:
                    rtp_sel = r
                    dirty = True
            return
        if y >= H - (KEY_BAR_H + 4):
            items = [("A", tr("启动", "Launch")), ("Y", tr("设置", "Settings")), ("X", tr("筛选", "Filter")),
                     ("B", tr("返回", "Back")), ("START", tr("退出", "Exit"))]
            c = Canvas()
            rects = key_bar_rects(c, items)
            _sdl.SDL_FreeSurface(c.s)
            kmap = {"A": "a", "Y": "y", "X": "x", "B": "b", "START": "start"}
            for idx, (x0, x1, _lb) in enumerate(rects):
                if x0 <= x <= x1:
                    do_action(kmap.get(items[idx][0], "b"))
                    return
            return
        # 下屏内容区：点左 1/3 上一个，点右 1/3 下一个，中间不动作防误触
        if x < W // 3:
            move(-1)
        elif x > W * 2 // 3:
            move(1)
        elif selected():
            dirty = True

    # 一次性渲染自检：PKRM_ONESHOT=1 画完两屏就退出（截图/CI 用）
    if os.environ.get("PKRM_ONESHOT") == "1":
        if os.environ.get("PKRM_SEL"):
            sel = max(0, min(len(games) - 1, int(os.environ["PKRM_SEL"])))
        if os.environ.get("PKRM_SCREEN") == "settings":
            screen = "settings"
        page = sel // PER_PAGE
        draw()
        time.sleep(float(os.environ.get("PKRM_HOLD", "1.0")))
        bridge.stop()
        return 0

    ev = ctypes.create_string_buffer(128)
    last_poll = time.monotonic()
    cov_mtime = {}

    def cov_ver(path):
        try:
            st = os.stat(path)
            return (int(st.st_mtime), st.st_size)
        except OSError:
            return None

    while True:
        try:
            # 低频后台刷新（每 3 秒一次）：后台 auto-cover 补出的封面、游戏退出时合成的封面、
            # 以及外部/游玩产生的存档变动都能在不重启启动器的情况下自动上屏。
            now_m = time.monotonic()
            if now_m - last_poll >= 3.0:
                last_poll = now_m
                for gg in games:
                    ch = refresh_game_fields(gg)
                    cv = gg.get("cover") or ""
                    ver = cov_ver(cv) if cv else None
                    if cov_mtime.get(cv) != ver and (cv in cov_mtime or ver is not None):
                        ch = True
                    cov_mtime[cv] = ver
                    if ch:
                        dirty = True
            if notice and time.monotonic() >= notice_until:
                notice = ""
                dirty = True
            if RTP_JOB["state"] == "running":
                dirty = True  # 下载进度持续刷新
            elif RTP_JOB.pop("refresh", False):
                # RTP 安装完成/失败：复核所有游戏的 RTP 状态并刷新界面
                for gg in games:
                    rg = gg.get("rgss")
                    if rg in (1, 2, 3):
                        ok, d = rtp_state(rg)
                        gg["rtp"], gg["rtp_dir"] = ok, d
                dirty = True
            if dirty:
                draw()
            # dummy 视频驱动没有窗口，初始化后会立刻塞一个 SDL_QUIT；这里忽略 SDL_QUIT，
            # 退出只走手柄（START / 双按 B）或键盘（s / 双按 Esc），或系统信号 SIGTERM。
            while _sdl.SDL_PollEvent(ev):
                etype = struct.unpack_from("<I", ev, 0)[0]
                if etype == 0x300:  # SDL_KEYDOWN
                    state, rep = struct.unpack_from("<BB", ev, 12)
                    sym = struct.unpack_from("<i", ev, 20)[0]
                    if state == 1 and not rep and sym in KEY_ACTIONS:
                        do_action(KEY_ACTIONS[sym])
            for act in kb.poll():
                do_action(act)
            on_touch()

            if joy:
                cur = [_sdl.SDL_JoystickGetButton(joy, i) for i in range(18)]
                for i in range(18):
                    if cur[i] and not prev[i]:
                        if i == 10:
                            # F 键在启动器内不退出（防误触；系统级热键交给 F 组合或 START）
                            continue
                        if screen in ("settings", "langpick", "rtp"):
                            if i == BTN_START:
                                do_action("start")
                            elif i == BTN_A:
                                do_action("a")
                            elif i == BTN_B:
                                do_action("b")
                            elif i == BTN_UP:
                                do_action("up")
                            elif i == BTN_DOWN:
                                do_action("down")
                            elif i == BTN_LEFT:
                                do_action("left")
                            elif i == BTN_RIGHT:
                                do_action("right")
                        else:
                            if i == BTN_A:
                                do_action("a")
                            elif i == BTN_Y:
                                do_action("y")
                            elif i == BTN_X:
                                do_action("x")
                            elif i == BTN_START:
                                do_action("start")
                            elif i == BTN_UP:
                                do_action("up")
                            elif i == BTN_DOWN:
                                do_action("down")
                            elif i == BTN_LEFT:
                                do_action("left")
                            elif i == BTN_RIGHT:
                                do_action("right")
                            elif i == BTN_B:
                                do_action("b")
                            elif i == BTN_L1:
                                do_action("page_prev")
                            elif i == BTN_R1:
                                do_action("page_next")
                prev = cur
                if b_first is not None and time.monotonic() - b_first > 0.6:
                    b_first = None
                v1 = _sdl.SDL_JoystickGetAxis(joy, 1)
                if screen in ("settings", "langpick", "rtp"):
                    if v1 < -12000 and axis_latch >= 0:
                        do_action("up")
                        axis_latch = -1
                    elif v1 > 12000 and axis_latch <= 0:
                        do_action("down")
                        axis_latch = 1
                    elif -6000 < v1 < 6000:
                        axis_latch = 0
                    if screen == "settings":
                        v0 = _sdl.SDL_JoystickGetAxis(joy, 0)
                        if not hasattr(_run_ui_loop, "_h_axis_latch"):
                            _run_ui_loop._h_axis_latch = 0
                        hl = _run_ui_loop._h_axis_latch
                        if v0 < -12000 and hl >= 0:
                            do_action("left")
                            _run_ui_loop._h_axis_latch = -1
                        elif v0 > 12000 and hl <= 0:
                            do_action("right")
                            _run_ui_loop._h_axis_latch = 1
                        elif -6000 < v0 < 6000:
                            _run_ui_loop._h_axis_latch = 0
                elif v1 < -12000 and axis_latch >= 0:
                    move(-COLS)
                    axis_latch = -1
                elif v1 > 12000 and axis_latch <= 0:
                    move(COLS)
                    axis_latch = 1
                elif -6000 < v1 < 6000:
                    axis_latch = 0
        except SystemExit as se:
            kb.close()
            bridge.stop()
            raise
        _sdl.SDL_Delay(33 if cfg.get("fps_limit") == 30 else 16)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("game", nargs="?")
    ap.add_argument("--render-png", metavar="DIR")
    ap.add_argument("--dump-index", action="store_true")
    ap.add_argument("--sel", type=int, default=0)
    ap.add_argument("--page", type=int, default=1)
    ap.add_argument("--screen", default="info", choices=["info", "settings", "langpick", "rtp"])
    ap.add_argument("--lang", default=None, choices=["zh", "en"], help="override UI language for --render-png")
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()

    # 1A：系统货架点某个游戏 → 带路径进来 → 直接起游戏，不显示启动器
    if a.game and os.path.exists(a.game):
        return 0 if launch_game(a.game) else 1

    sig = current_sig()
    idx = load_index()
    games = (idx or {}).get("games") or []
    # 索引签名不一致、版本升级（v2 引擎/存档新口径）或路径失效时重扫，杜绝标题与封面错位
    if games and (idx.get("version") != 2 or idx.get("sig") != sig
                  or not all(os.path.exists(g["path"]) for g in games)):
        games = []
    # 启动时先复核封面是否已补齐
    for g in games:
        if not g.get("cover") or not os.path.isfile(g["cover"]):
            g["cover"] = cover_for(g.get("stem") or os.path.splitext(os.path.basename(g["path"]))[0])
    if not games or a.dump_index:
        games = scan()
        sig = current_sig()
        try:
            os.makedirs(os.path.dirname(INDEX_PATH), exist_ok=True)
            with open(INDEX_PATH, "w", encoding="utf-8") as fh:
                json.dump({"version": 2, "sig": sig, "games": games}, fh, ensure_ascii=False)
        except OSError:
            pass
    if a.list:
        for i, g in enumerate(games):
            print("%2d  %-32s %s  %-6s %s" % (i, g["title"], CARD[g["card"]],
                                              human(g["size"]), g["path"]))
        return 0
    if a.dump_index:
        print(json.dumps({"version": 2, "games": games}, ensure_ascii=False, indent=1))
        return 0
    if a.render_png:
        os.makedirs(a.render_png, exist_ok=True)
        set_cur_lang(a.lang or load_settings()["language"])
        if a.screen == "langpick":
            t, b = langpick_screens(0), langpick_bottom_screen(0)
        else:
            t = top_screen(games, a.sel, a.page)
            if a.screen == "settings":
                b = settings_screen(games, a.sel, 0, load_settings(), "", 0)
            elif a.screen == "rtp":
                b = rtp_screen(a.sel)
            else:
                b = bottom_screen(games, a.sel, a.screen)
        t.save_png(os.path.join(a.render_png, "top.png"))
        b.save_png(os.path.join(a.render_png, "bottom.png"))
        print("render ->", a.render_png)
        return 0
    if not games:
        print("pocketrm: 没扫到游戏，检查 /data/roms/rpgss 或 /run/sd2/roms/rpgss",
              file=sys.stderr)
        return 2
    return run_ui(games)


def _bail(exc):
    """未捕获异常时：留证据 + 完整释放桥接与 DRM（避免残留桥推黑帧占死双屏）。"""
    import traceback
    try:
        with open(_log_path("pocketrm-picker.err"), "a") as fh:
            fh.write("\n=== %s ===\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
            traceback.print_exc(file=fh)
    except OSError:
        pass
    try:
        b = Bridge()
        try:
            b.pid = int(open(BRIDGE_PID).read().strip())
        except (OSError, ValueError):
            b.pid = 0
        b.stop()
    except Exception:
        pass
    traceback.print_exc()


def enable_fault_log():
    """开启 faulthandler：C 层段错误（ctypes/字体/SDL）也能把精确行号写进诊断日志。"""
    import faulthandler
    try:
        fd = os.open(_log_path("pocketrm-picker.err"), os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o644)
        faulthandler.enable(file=fd)
    except OSError:
        faulthandler.enable()


if __name__ == "__main__":
    enable_fault_log()
    try:
        sys.exit(main())
    except SystemExit:
        raise
    except BaseException as e:  # noqa: BLE001 - 顶层兜底
        _bail(e)
        sys.exit(1)



