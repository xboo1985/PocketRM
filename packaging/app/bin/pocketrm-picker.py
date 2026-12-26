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
import hashlib
import json
import os
import re
import struct
import subprocess
import sys
import time
import zipfile
import zlib

W, H = 640, 480
FONT_PATH = "/usr/share/banana/rnds/fonts/fusion-pixel-12px-proportional-zh_hans.ttf"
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


_sdl = ctypes.CDLL("libSDL2-2.0.so.0")
try:
    _img = ctypes.CDLL("libSDL2_image-2.0.so.0")
except OSError:
    _img = None
_ttf = ctypes.CDLL("libSDL2_ttf-2.0.so.0")

_sdl.SDL_Init.argtypes = [ctypes.c_uint32]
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

SDL_INIT_VIDEO = 0x00000020
SDL_INIT_JOYSTICK = 0x00000200
SDL_INIT_GAMECONTROLLER = 0x00002000
ABGR8888 = 0x16762004  # 内存字节序 R,G,B,A，与桥接 SHM 的 RGBA8888 一致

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

    def __init__(self, w=W, h=H):
        self.w, self.h = w, h
        self.s = surf(w, h)
        self.clear(BG)

    def font(self, size):
        f = Canvas._fonts.get(size)
        if f is None:
            f = _ttf.TTF_OpenFont(FONT_PATH.encode(), size)
            Canvas._fonts[size] = f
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
        self.rect(x, y, w, h, BG)
        yy = y
        row = 0
        while yy < y + h:
            xx = x + (s if row % 2 == 0 else 0)
            while xx < x + w:
                self.rect(xx, yy, min(s, x + w - xx), min(s, y + h - yy), BG2)
                xx += s * 2
            yy += s
            row += 1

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

    def image(self, path, x, y, w, h, mode="fit"):
        """贴图；mode=fit 等比缩放居中，fill 等比铺满并裁剪居。"""
        if not path or not os.path.isfile(path) or _img is None:
            return False
        src = _img.IMG_Load(path.encode())
        if not src:
            return False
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
        _sdl.SDL_FreeSurface(src)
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
BRIDGE_BIN = "/data/store/apps/easyrpg/bin/easyrpg-app-bridge"
BRIDGE_PID = "/run/banana/pocketrm-app-bridge.pid"
BRIDGE_LOG = "/tmp/pocketrm-app-bridge.log"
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

    def _alive(self):
        if not self.pid:
            return False
        try:
            os.kill(self.pid, 0)
            return True
        except OSError:
            return False

    def start(self, timeout=4.0):
        if not os.path.isfile(BRIDGE_BIN):
            print("pocketrm: 缺少双屏桥接 %s" % BRIDGE_BIN, file=sys.stderr)
            return False
        self.top = ShmCanvas(SHM_TOP)
        self.bottom = ShmCanvas(SHM_BOTTOM)
        # 先铺黑，避免桥接起来瞬间闪上一帧旧画面
        black = bytes(FRAME)
        self.top.present(black)
        self.bottom.present(black)
        log = open(BRIDGE_LOG, "ab")
        p = subprocess.Popen([BRIDGE_BIN], stdin=subprocess.DEVNULL,
                             stdout=log, stderr=log, close_fds=True,
                             start_new_session=True)
        log.close()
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
                return False
            if self.top.ready() and self.bottom.ready():
                return True
            time.sleep(0.05)
        print("pocketrm: 桥接就绪超时，见 %s" % BRIDGE_LOG, file=sys.stderr)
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
        if self._alive():
            try:
                os.kill(self.pid, 15)
            except OSError:
                pass
            for _ in range(60):
                if not self._alive():
                    break
                time.sleep(0.05)
            if self._alive():
                try:
                    os.kill(self.pid, 9)
                except OSError:
                    pass
        self.pid = 0
        for c in (self.top, self.bottom):
            if c:
                c.close()
        self.top = self.bottom = None
        for f in (BRIDGE_PID, SHM_TOP, SHM_BOTTOM):
            try:
                os.unlink(f)
            except OSError:
                pass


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
    lib = _ini_get(ini_text, "Library").lower()
    if "rgss300" in lib or "rgss301" in lib:
        return 3
    if "rgss202" in lib or "rgss200" in lib:
        return 2
    if "rgss104" in lib or "rgss102" in lib:
        return 1
    low = [n.lower() for n in names]
    if "game.rgss3a" in low:
        return 3
    if "game.rgss2a" in low:
        return 2
    if "game.rgssad" in low:
        return 1
    return 3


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


def save_stats(title):
    for root in SAVE_ROOT, "/data/roms/savestates/rpgss":
        d = os.path.join(root, title, "data")
        if os.path.isdir(d):
            files = [f for f in os.listdir(d)
                     if f.lower().startswith("save") or f.lower().endswith((".rvdata2", ".rxdata", ".rvdata"))]
            last = 0
            for f in files:
                try:
                    last = max(last, os.path.getmtime(os.path.join(d, f)))
                except OSError:
                    pass
            return len(files), last, d
    return 0, 0, ""


def rtp_state(rgss):
    name = {1: "XP", 2: "VX", 3: "VXAce"}[rgss]
    for root in ("/run/sd2/roms/rpgss/_rtp", "/data/roms/rpgss/_rtp"):
        d = os.path.join(root, name)
        if os.path.isdir(d):
            return True, d
    return False, ""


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
                low = [f.lower() for f in os.listdir(path)]
                kind = "folder" if any(m in low for m in MARKERS) else None
                if kind:
                    names = low
                    p = os.path.join(path, "Game.ini")
                    if os.path.isfile(p):
                        try:
                            ini = _decode(open(p, "rb").read())
                        except OSError:
                            ini = ""
                    title = clean_title(_ini_get(ini, "Title")) or name
            elif name.lower().endswith(".zip"):
                kind = "zip"
                try:
                    with zipfile.ZipFile(path) as z:
                        low = [i.filename.split("/")[-1].lower() for i in z.infolist()]
                        if any(m in low for m in MARKERS):
                            names = low
                            cands = [i for i in z.infolist()
                                     if i.filename.lower().endswith("game.ini")]
                            cands.sort(key=lambda i: i.filename.count("/"))
                            if cands:
                                ini = _decode(z.read(cands[0]))
                        else:
                            kind = None
                except (OSError, zipfile.BadZipFile):
                    kind = None
                title = clean_title(_ini_get(ini, "Title")) or name[:-4]
            if not kind:
                continue
            rg = rgss_version(names, ini)
            size = size_of(path)
            scount, slast, sdir = save_stats(title)
            ok, rtpdir = rtp_state(rg)
            games.append({
                "path": path, "kind": kind, "card": card, "title": title,
                "stem": name[:-4] if kind == "zip" else name,
                "rgss": rg, "size": size,
                "cover": cover_for(name[:-4] if kind == "zip" else name),
                "cache": cache_dir_for(path),
                "rtp": ok, "rtp_dir": rtpdir,
                "saves": scount, "save_last": slast, "save_dir": sdir,
                "mtime": int(os.path.getmtime(path)),
            })
    return games


def load_index():
    try:
        with open(INDEX_PATH, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def build_index():
    games = scan()
    return {"version": 1, "scanned_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            "games": games}


# ---------------- 排版 ----------------
ENGINE = {1: "RGSS1 · RPG Maker XP", 2: "RGSS2 · RPG Maker VX", 3: "RGSS3 · RPG Maker VX Ace"}
CARD = {1: "卡1", 2: "卡2"}
COLS, ROWS = 4, 2
CELL_W, CELL_H, GAP, MARGIN = 150, 196, 6, 10
COVER_H = 140


def top_screen(games, sel=0, page=1):
    c = Canvas()
    c.checker(0, 0, W, H)
    # 顶栏
    c.rect(0, 0, W, 40, (15, 18, 21))
    c.rect(0, 39, W, 1, LINE)
    c.frame(10, 8, 132, 24, ACC, 2)
    c.text(18, 13, "PocketRM", 12, ACC)
    c.text(96, 14, "v0.3.0", 12, DIM)
    chips = [("全部", True), ("卡1", False), ("卡2", False), ("最近", False)]
    x = 156
    for label, on in chips:
        w = c.text_size(label, 12)[0] + 20
        c.rect(x, 9, w, 22, (38, 32, 16) if on else (22, 26, 30))
        c.frame(x, 9, w, 22, ACC if on else LINE, 1)
        c.text_center(x + w // 2, 14, label, 12, ACC if on else DIM)
        x += w + 6
    c.text_right(W - 12, 14, "%d 个游戏" % len(games), 12, DIM)

    per = COLS * ROWS
    start = (page - 1) * per
    chunk = games[start:start + per]
    for i, g in enumerate(chunk):
        col, row = i % COLS, i // COLS
        x0 = MARGIN + col * (CELL_W + GAP)
        y0 = 46 + row * (CELL_H + 8)
        idx = start + i
        is_sel = (idx == sel)
        c.rect(x0, y0, CELL_W, CELL_H, PANEL)
        if g["cover"]:
            c.image(g["cover"], x0, y0, CELL_W, COVER_H, "fill")
            c.rect(x0, y0, CELL_W, COVER_H, (0, 0, 0), 110)
            cw = int(COVER_H * 320 / 448)
            c.image(g["cover"], x0 + (CELL_W - cw) // 2, y0, cw, COVER_H, "fit")
        else:
            c.rect(x0, y0, CELL_W, COVER_H, (26, 30, 34))
            c.text_center(x0 + CELL_W // 2, y0 + COVER_H // 2 - 14, "缺封面", 12, FAINT)
            c.text_center(x0 + CELL_W // 2, y0 + COVER_H // 2 + 4, "启动时生成", 12, FAINT)
        c.text(x0 + 7, y0 + COVER_H + 10,
               c.ellipsis(g["title"], CELL_W - 14, 12), 12, ACC if is_sel else TXT)
        meta = "%s · %s" % (CARD[g["card"]], human(g["size"]))
        c.text(x0 + 7, y0 + COVER_H + 32, meta, 12, DIM)
        if g["saves"]:
            c.text_right(x0 + CELL_W - 6, y0 + COVER_H + 32, "%d档" % g["saves"], 12, FAINT)
        if is_sel:
            c.frame(x0 - 1, y0 - 1, CELL_W + 2, CELL_H + 2, ACC, 2)
            for cx, cy, dx, dy in ((x0 - 1, y0 - 1, 1, 1), (x0 + CELL_W + 1, y0 - 1, -1, 1),
                                   (x0 - 1, y0 + CELL_H + 1, 1, -1),
                                   (x0 + CELL_W + 1, y0 + CELL_H + 1, -1, -1)):
                c.rect(min(cx, cx + 9 * dx), cy, 10, 3, ACC_HI)
                c.rect(cx, min(cy, cy + 9 * dy), 3, 10, ACC_HI)

    pages = max(1, (len(games) + per - 1) // per)
    dy = 458
    dw = 16
    x = (W - (pages * (dw + 6) - 6)) // 2
    for i in range(pages):
        c.rect(x, dy, dw, 6, ACC if i + 1 == page else (60, 66, 72))
        x += dw + 6
    c.text_right(W - 12, dy - 4, "%d/%d" % (page, pages), 12, DIM)
    return c


def desc_for(g):
    db = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "assets",
                      "gameinfo.json")
    try:
        with open(db, encoding="utf-8") as fh:
            entry = json.load(fh).get("games", {}).get(g["title"]) or \
                json.load(fh).get("games", {}).get(g["stem"])
        if entry and entry.get("desc"):
            return entry["desc"], "资料库"
    except (OSError, ValueError):
        pass
    return "暂无简介。可编辑 apps/pocketrm/assets/gameinfo.json 补充，或在游戏包内放 README.txt。", "未收录"


def bottom_screen(games, sel=0, screen="info"):
    if screen == "settings":
        return settings_screen(games, sel)
    c = Canvas()
    c.checker(0, 0, W, H)
    g = games[sel] if games else {"title": "—", "rgss": 3, "card": 2, "size": 0,
                                  "path": "", "saves": 0, "save_last": 0,
                                  "rtp": False, "cover": "", "cache": ""}
    c.rect(0, 0, W, 36, (15, 18, 21))
    c.rect(0, 35, W, 1, LINE)
    c.text(12, 11, "游戏信息", 12, ACC)
    c.text_right(W - 12, 11, "第 %d 个 / 共 %d 个" % (sel + 1, len(games)), 12, DIM)

    c.text(12, 44, c.ellipsis(g["title"], W - 24, 24), 24, TXT)
    c.text(12, 76, "%s · %s · %s" % (ENGINE.get(g["rgss"], "RGSS?"),
                                     CARD[g["card"]], human(g["size"])), 12, DIM)
    c.text(12, 92, c.ellipsis(g["path"], W - 24, 12), 12, FAINT)

    desc, src = desc_for(g)
    c.rect(12, 114, W - 24, 132, PANEL)
    c.frame(12, 114, W - 24, 132, LINE, 1)
    y = 124
    for ln in c.wrap(desc, W - 44, 12)[:5]:
        c.text(22, y, ln, 12, TXT)
        y += 21
    c.text_right(W - 22, 114 + 132 - 20, src, 12, FAINT)

    # 数据行
    last = time.strftime("%m-%d %H:%M", time.localtime(g["save_last"])) if g["save_last"] else "—"
    rows = [("存档", "%d 个 · 最近 %s" % (g["saves"], last) if g["saves"] else "无存档"),
            ("RTP", ("%s 已就位" % {1: "XP", 2: "VX", 3: "VX Ace"}[g["rgss"]]) if g["rtp"]
             else "缺少 %s 资源" % {1: "XP", 2: "VX", 3: "VX Ace"}[g["rgss"]])]
    y = 256
    for i, (k, v) in enumerate(rows):
        x = 12 + (i % 2) * 312
        c.text(x, y, k, 12, FAINT)
        c.text(x + 62, y, c.ellipsis(v, 230, 12), 12, TXT)

    # 体检行
    y = 288
    items = [(GRN if g["cover"] else ORG,
              "封面", os.path.basename(g["cover"]) if g["cover"] else "缺，启动时自动生成"),
             (GRN if os.path.isdir(g["cache"]) else ORG,
              "缓存", "已解包" if os.path.isdir(g["cache"]) else "首次启动时解包"),
             (GRN, "字体", "引擎内置兜底 + 自带字体登记")]
    for color, k, v in items:
        c.rect(12, y + 4, 6, 6, color)
        c.text(24, y, k, 12, TXT)
        c.text(64, y, c.ellipsis(v, W - 80, 12), 12, DIM)
        y += 24

    key_bar(c, [("A", "启动"), ("Y", "设置"), ("X", "筛选"), ("B", "返回"), ("START", "退出")])
    return c


def settings_screen(games=None, sel=0):
    c = Canvas()
    c.checker(0, 0, W, H)
    c.rect(0, 0, W, 36, (15, 18, 21))
    c.rect(0, 35, W, 1, LINE)
    c.text(12, 11, "设置", 12, ACC)
    c.text_right(W - 12, 11, "1 / 2", 12, DIM)
    rows = [("扫描目录", "卡1 + 卡2 · rpgss", ""),
            ("画面缩放", "最近邻（锐利）", "A 切换"),
            ("下屏亮度", "60%", "← →"),
            ("上屏帧率上限", "60 FPS", "A 切换"),
            ("存档自动备份", "开 · 启动前", "A 切换"),
            ("清理缩略图缓存", "38 MB", "A 执行"),
            ("生成诊断包", "日志 + 配置 + 体检", "A 执行")]
    y = 50
    for i, (k, v, hint) in enumerate(rows):
        is_sel = (i == 1)
        c.rect(10, y, W - 20, 34, (38, 32, 16) if is_sel else PANEL)
        c.frame(10, y, W - 20, 34, ACC if is_sel else LINE, 1)
        c.text(22, y + 11, k, 12, ACC if is_sel else TXT)
        c.text(236, y + 11, v, 12, TXT if is_sel else DIM)
        if hint:
            c.text_right(W - 22, y + 11, hint, 12, DIM)
        y += 40
    key_bar(c, [("A", "确认"), ("B", "返回"), ("START", "保存退出")])
    return c


def key_bar(c, items):
    c.rect(0, H - 40, W, 40, (15, 18, 21))
    c.rect(0, H - 40, W, 1, LINE)
    x = 12
    for k, label in items:
        tw = c.text_size(k, 12)[0]
        w = max(18, tw + 12)
        c.rect(x, H - 29, w, 18, (232, 234, 234))
        c.text_center(x + w // 2, H - 26, k, 12, (16, 18, 20))
        c.text(x + w + 6, H - 25, label, 12, DIM)
        x += w + 6 + c.text_size(label, 12)[0] + 14


APP_DIR = os.path.dirname(os.path.abspath(__file__))
LAUNCH = os.path.join(APP_DIR, "..", "launch-game.sh")
BTN_A, BTN_B = 1, 0
BTN_X, BTN_Y = 2, 3
BTN_SELECT, BTN_START = 8, 9
BTN_UP, BTN_DOWN, BTN_LEFT, BTN_RIGHT = 13, 14, 15, 16
BTN_HOME = 10
COLS, ROWS = 4, 2
PER_PAGE = COLS * ROWS
FILTERS = ("全部", "卡1", "卡2")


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


def launch_game(path):
    """交出 DRM：停桥接 → 跑 launch-game.sh → 回来重开双屏。"""
    print("pocketrm: 启动 %s" % path, file=sys.stderr)
    subprocess.call(["sh", os.path.abspath(LAUNCH), path])
    return True


def run_ui(games):
    bridge = Bridge()
    if not bridge.start():
        return 3
    joy = open_joystick()
    filt = 0
    sel = 0          # 当前筛选下的下标
    page = 0
    screen = "grid"  # grid | settings
    set_sel = 1
    dirty = True
    prev = [0] * 18
    axis_latch = 0
    b_first = None
    home_since = None
    rc = 0

    def shown():
        if filt == 0:
            return games
        return [g for g in games if g["card"] == filt]

    def selected():
        v = shown()
        return v[sel] if v and sel < len(v) else None

    def draw():
        nonlocal dirty
        v = shown()
        if screen == "settings":
            top = top_screen(v or games, min(sel, max(0, len(v) - 1)), page + 1)
            bottom = settings_screen(v or games, 0)
        else:
            top = top_screen(v or games, min(sel, max(0, len(v) - 1)), page + 1)
            bottom = bottom_screen(v or games, min(sel, max(0, len(v) - 1)))
        bridge.present(top, bottom)
        dirty = False

    def move(delta):
        nonlocal sel, page, dirty
        v = shown()
        if not v:
            return
        sel = (sel + delta) % len(v)
        page = sel // PER_PAGE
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
    while True:
        if dirty:
            draw()
        while _sdl.SDL_PollEvent(ev):
            etype = ctypes.cast(ev, ctypes.POINTER(ctypes.c_uint32)).contents.value
            if etype == 0x100:  # SDL_QUIT
                bridge.stop()
                return rc
        t = bridge.touch()
        if t and t[2] == 1 and screen == "grid" and selected():
            bridge.stop()
            launch_game(selected()["path"])
            if not bridge.start():
                return 3
            dirty = True
            prev = [0] * 18

        if joy:
            cur = [_sdl.SDL_JoystickGetButton(joy, i) for i in range(18)]
            for i in range(18):
                if cur[i] and not prev[i]:
                    if i == BTN_HOME:
                        home_since = time.monotonic()
                    if screen == "settings":
                        if i == BTN_START:
                            screen = "grid"
                            dirty = True
                        elif i == BTN_B:
                            screen = "grid"
                            dirty = True
                    else:
                        if i == BTN_A and selected():
                            bridge.stop()
                            launch_game(selected()["path"])
                            if not bridge.start():
                                return 3
                            dirty = True
                            cur = [0] * 18
                        elif i == BTN_Y:
                            screen = "settings"
                            dirty = True
                        elif i == BTN_X:
                            filt = (filt + 1) % len(FILTERS)
                            sel, page, dirty = 0, 0, True
                        elif i == BTN_START:
                            bridge.stop()
                            return rc
                        elif i == BTN_UP:
                            move(-COLS)
                        elif i == BTN_DOWN:
                            move(COLS)
                        elif i == BTN_LEFT:
                            move(-1)
                        elif i == BTN_RIGHT:
                            move(1)
                        elif i == BTN_B:
                            now = time.monotonic()
                            if b_first is not None and now - b_first <= 0.6:
                                bridge.stop()
                                return rc
                            b_first = now
                prev[i] = cur[i]
            if b_first is not None and time.monotonic() - b_first > 0.6:
                b_first = None
            v1 = _sdl.SDL_JoystickGetAxis(joy, 1)
            if v1 < -12000 and axis_latch >= 0:
                move(-COLS)
                axis_latch = -1
            elif v1 > 12000 and axis_latch <= 0:
                move(COLS)
                axis_latch = 1
            elif -6000 < v1 < 6000:
                axis_latch = 0
        _sdl.SDL_Delay(16)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("game", nargs="?")
    ap.add_argument("--render-png", metavar="DIR")
    ap.add_argument("--dump-index", action="store_true")
    ap.add_argument("--sel", type=int, default=0)
    ap.add_argument("--page", type=int, default=1)
    ap.add_argument("--screen", default="info", choices=["info", "settings"])
    ap.add_argument("--list", action="store_true")
    a = ap.parse_args()

    # 1A：系统货架点某个游戏 → 带路径进来 → 直接起游戏，不显示启动器
    if a.game and os.path.exists(a.game):
        return 0 if launch_game(a.game) else 1

    idx = load_index()
    games = (idx or {}).get("games") or []
    if not games or a.dump_index:
        games = scan()
    if a.list:
        for i, g in enumerate(games):
            print("%2d  %-32s %s  %-6s %s" % (i, g["title"], CARD[g["card"]],
                                              human(g["size"]), g["path"]))
        return 0
    if a.dump_index:
        print(json.dumps({"version": 1, "games": games}, ensure_ascii=False, indent=1))
        return 0
    if a.render_png:
        os.makedirs(a.render_png, exist_ok=True)
        t = top_screen(games, a.sel, a.page)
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


if __name__ == "__main__":
    sys.exit(main())



