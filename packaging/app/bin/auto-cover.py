#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""自动封面生成器 — 从游戏包内解出标题画面，缩放成货架封面。

用法（在掌机上）：
    python3 auto-cover.py            # 扫描并生成缺的封面
    python3 auto-cover.py --force    # 连已有封面一起重生成
    python3 auto-cover.py --dry-run  # 只列出要处理的游戏

规则：
  * 封面路径 = <roms>/rpgss/media/box/<游戏文件名去扩展名>.png
    （banana-ui 的 box 规则：先 png 后 jpg，按文件名 stem 匹配）
  * 缺封面时，从游戏包里取标题画面：
      1. 读 Data/System.rvdata2（或 XP 的 System.rxdata / System.rvdata）里的
         @title1_name / @title_name；
      2. 到 Graphics/Titles1（VX/VX Ace）或 Graphics/Titles（XP）下找
         <名字>.png/.jpg/...，标题图既可能在游戏目录/zip 的散装文件里，
         也可能在 Game.rgss3a / Game.rgss2a / Game.rgssad 加密档案里；
      3. XP 游戏若没有标准 Titles 图，退回 Graphics/Pictures/Title-BG*.png。
  * 封面 320×448：标题画面等比缩放居中，上下空白用同一张图的模糊放大铺底；
    有 @title2_name（Titles2 前景图）时按同一比例叠在中央。
  * 找不到标题图的游戏不生成封面（不再画文字占位卡）。
  * 幂等：默认跳过已存在的封面；--force 才覆盖。
  * 只处理游戏文件夹（含 Game.ini / Game.rgss3a / Game.rgss2a / Game.rgssad）
    与 .zip 打包游戏，不碰 media、缓存等目录。

实现说明：掌机无 PIL/ImageMagick，缩放/解码用 ctypes 调系统 SDL2_image +
SDL2，像素合成后用标准库 zlib 手写 PNG。无任何 pip 依赖。
"""
import os
import sys
import ctypes
import re
import struct
import zipfile
import zlib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    import engine_probe
except Exception:
    engine_probe = None

# ---------------- 路径与常量 ----------------
ROOTS = [
    p for p in (os.environ.get("RPGSS_DIR", "/data/roms/rpgss"),
                "/run/sd2/roms/rpgss")
    if os.path.isdir(p)
] or ["/data/roms/rpgss"]

W, H = 320, 448
EXTS = (".png", ".jpg", ".jpeg", ".bmp", ".webp")
MARKERS = ("game.ini", "game.rgss3a", "game.rgss2a", "game.rgssad")
ARCHIVES = ("game.rgss3a", "game.rgss2a", "game.rgssad")
SYSTEM_FILES = ("data/system.rvdata2", "data/system.rxdata",
                "data/system.rvdata")
SDL_PIXELFORMAT_RGBA8888 = 0x16462004

# ---------------- SDL ctypes ----------------
VP = ctypes.c_void_p


class PixelFormat(ctypes.Structure):
    _fields_ = [("format", ctypes.c_uint32), ("palette", VP),
                ("bits_per_pixel", ctypes.c_ubyte), ("bytes_per_pixel", ctypes.c_ubyte),
                ("Rmask", ctypes.c_uint32), ("Gmask", ctypes.c_uint32),
                ("Bmask", ctypes.c_uint32), ("Amask", ctypes.c_uint32)]


class Surface(ctypes.Structure):
    _fields_ = [("flags", ctypes.c_uint32), ("format", ctypes.POINTER(PixelFormat)),
                ("w", ctypes.c_int), ("h", ctypes.c_int), ("pitch", ctypes.c_int),
                ("pixels", VP)]


_sdl = _img = None


def init_sdl():
    global _sdl, _img
    if _sdl is not None:
        return True
    try:
        _sdl = ctypes.CDLL("libSDL2-2.0.so.0")
        _img = ctypes.CDLL("libSDL2_image-2.0.so.0")
    except OSError:
        _sdl = None
        return False
    _sdl.SDL_Init.argtypes = [ctypes.c_uint32]
    _sdl.SDL_Init(0)
    _sdl.SDL_ConvertSurfaceFormat.restype = VP
    _sdl.SDL_ConvertSurfaceFormat.argtypes = [VP, ctypes.c_uint32, ctypes.c_uint32]
    _sdl.SDL_FreeSurface.argtypes = [VP]
    _sdl.SDL_RWFromConstMem.restype = VP
    _sdl.SDL_RWFromConstMem.argtypes = [VP, ctypes.c_int]
    _sdl.SDL_CreateRGBSurfaceWithFormat.restype = VP
    _sdl.SDL_CreateRGBSurfaceWithFormat.argtypes = [
        ctypes.c_uint32, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_uint32]
    _sdl.SDL_UpperBlitScaled.restype = ctypes.c_int
    _sdl.SDL_UpperBlitScaled.argtypes = [VP, VP, VP, VP]
    _img.IMG_Load_RW.restype = VP
    _img.IMG_Load_RW.argtypes = [VP, ctypes.c_int]
    return True


def surface_rgba(surf):
    if not surf:
        return None
    conv = _sdl.SDL_ConvertSurfaceFormat(surf, SDL_PIXELFORMAT_RGBA8888, 0)
    target = conv or surf
    S = ctypes.cast(target, ctypes.POINTER(Surface)).contents
    w, h, pitch = S.w, S.h, S.pitch
    raw = bytes((ctypes.c_ubyte * (pitch * h)).from_address(S.pixels))
    rb = w * 4
    if pitch != rb:
        raw = b"".join(raw[y * pitch:y * pitch + rb] for y in range(h))
    # SDL_PIXELFORMAT_RGBA8888 小端内存字节序为 BGRA -> RGBA，用 C 速度步长切片互换
    out = bytearray(w * h * 4)
    out[0::4] = raw[3::4]
    out[1::4] = raw[2::4]
    out[2::4] = raw[1::4]
    out[3::4] = raw[0::4]
    if conv:
        _sdl.SDL_FreeSurface(conv)
    return w, h, out


def load_surface(data):
    """把图片字节 JPEG/PNG/... 解码成 SDL Surface（RGBA8888）。"""
    if not data:
        return None
    buf = ctypes.create_string_buffer(bytes(data), len(data))
    rw = _sdl.SDL_RWFromConstMem(ctypes.cast(buf, VP), len(data))
    if not rw:
        return None
    surf = _img.IMG_Load_RW(rw, 1)
    if not surf:
        return None
    conv = _sdl.SDL_ConvertSurfaceFormat(surf, SDL_PIXELFORMAT_RGBA8888, 0)
    _sdl.SDL_FreeSurface(surf)
    return conv


def scale_surface(surf, tw, th):
    tw = max(1, int(tw))
    th = max(1, int(th))
    dst = _sdl.SDL_CreateRGBSurfaceWithFormat(
        0, tw, th, 32, SDL_PIXELFORMAT_RGBA8888)
    if not dst:
        return None
    _sdl.SDL_UpperBlitScaled(surf, None, dst, None)
    return dst


# ---------------- PNG 写出 ----------------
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
    tmp = "%s.tmp.%d" % (path, os.getpid())
    with open(tmp, "wb") as f:
        f.write(png)
    os.replace(tmp, path)


def surface_rgb_compact(surf, w, h):
    """直接取 surface 缩放/转换为 RGB 紧凑缓冲（供小尺寸模糊底使用）。"""
    dst = _sdl.SDL_CreateRGBSurfaceWithFormat(0, w, h, 32, SDL_PIXELFORMAT_RGBA8888)
    if not dst:
        return None
    _sdl.SDL_UpperBlitScaled(surf, None, dst, None)
    _, _, bpx = surface_rgba(dst)
    _sdl.SDL_FreeSurface(dst)
    rgb = bytearray(w * h * 3)
    rgb[0::3] = bpx[0::4]
    rgb[1::3] = bpx[1::4]
    rgb[2::3] = bpx[2::4]
    return rgb


def box_blur_rgb_sized(src, w, h, r=2, passes=2):
    """w×h RGB 缓冲的盒模糊（边界按最近像素延拓）。"""
    buf = bytearray(src)
    n1, n2 = h, w
    for _ in range(passes):
        for horiz in (True, False):
            dst = bytearray(len(buf))
            span = 2 * r + 1
            lines = n1 if horiz else n2
            ln_step = w * 3 if horiz else 3
            st = 3 if horiz else w * 3
            ext = w if horiz else h
            for ln in range(lines):
                base = ln * ln_step
                a0 = a1 = a2 = 0
                for k in range(-r, r + 1):
                    idx = 0 if k < 0 else (ext - 1 if k >= ext else k)
                    p = base + idx * st
                    a0 += buf[p]; a1 += buf[p + 1]; a2 += buf[p + 2]
                for i in range(ext):
                    p = base + i * st
                    dst[p] = a0 // span; dst[p + 1] = a1 // span; dst[p + 2] = a2 // span
                    oi = i - r
                    ii = i + r + 1
                    oi = 0 if oi < 0 else (ext - 1 if oi >= ext else oi)
                    ii = 0 if ii < 0 else (ext - 1 if ii >= ext else ii)
                    po = base + oi * st
                    pi = base + ii * st
                    a0 += buf[pi] - buf[po]; a1 += buf[pi + 1] - buf[po + 1]; a2 += buf[pi + 2] - buf[po + 2]
            buf = dst
    return buf


def upscale_nearest_rgb(src, sw, sh, dw, dh):
    """与 SDL_UpperBlitScaled 中心采样一致的最近邻 RGB 放大。"""
    out = bytearray(dw * dh * 3)
    xmap = [min(sw - 1, (x * sw) // dw) for x in range(dw)]
    row_cache = {}
    for y in range(dh):
        sy = min(sh - 1, (y * sh) // dh)
        if sy not in row_cache:
            srow = bytearray(src[sy * sw * 3:(sy + 1) * sw * 3])
            drow = bytearray(dw * 3)
            # 按 run 展开相同源列，减少 Python 循环
            last = -1
            for dx, sx in enumerate(xmap):
                if sx != last:
                    seg_start = dx
                    last = sx
                drow[dx * 3] = srow[sx * 3]
                drow[dx * 3 + 1] = srow[sx * 3 + 1]
                drow[dx * 3 + 2] = srow[sx * 3 + 2]
            row_cache[sy] = bytes(drow)
        out[y * dw * 3:(y + 1) * dw * 3] = row_cache[sy]
    return out


def crop_rgb(src, sw, ox, oy, cw, ch):
    out = bytearray(cw * ch * 3)
    stride = cw * 3
    for y in range(ch):
        s = ((oy + y) * sw + ox) * 3
        out[y * stride:(y + 1) * stride] = src[s:s + stride]
    return out


# ---------------- 封面合成 ----------------
def paste_rgba(dst, src, sw, sh, x0, y0):
    """把 RGBA 图 src 以 alpha 混合贴到 RGB 画布 dst 的 (x0,y0)。"""
    # 快路径：完全不透明时按行用步长 slice 赋值（C 速度）
    if src[3::4] == b"\xff" * (sw * sh) and x0 >= 0 and y0 >= 0 and x0 + sw <= W and y0 + sh <= H:
        for y in range(sh):
            srow = y * sw * 4
            drow = ((y0 + y) * W + x0) * 3
            dseg = dst[drow:drow + sw * 3]
            px = src[srow:srow + sw * 4]
            dseg[0::3] = px[0::4]
            dseg[1::3] = px[1::4]
            dseg[2::3] = px[2::4]
            dst[drow:drow + sw * 3] = dseg
        return
    for y in range(sh):
        dy = y0 + y
        if dy < 0 or dy >= H:
            continue
        srow = y * sw * 4
        drow = dy * W * 3
        for x in range(sw):
            dx = x0 + x
            if dx < 0 or dx >= W:
                continue
            si = srow + x * 4
            a = src[si + 3]
            if a == 0:
                continue
            di = drow + dx * 3
            if a == 255:
                dst[di] = src[si]
                dst[di + 1] = src[si + 1]
                dst[di + 2] = src[si + 2]
            else:
                ia = 255 - a
                dst[di] = (dst[di] * ia + src[si] * a) // 255
                dst[di + 1] = (dst[di + 1] * ia + src[si + 1] * a) // 255
                dst[di + 2] = (dst[di + 2] * ia + src[si + 2] * a) // 255


def box_blur_rgb(buf, r=12, passes=2):
    """对 w×h 的 RGB 缓冲做可分离盒式模糊（近似高斯），给封面背景铺底。"""
    for _ in range(passes):
        for horizontal in (True, False):
            src = buf
            dst = bytearray(len(src))
            n = W if horizontal else H
            lines = H if horizontal else W
            stride = 3 if horizontal else W * 3
            line_step = W * 3 if horizontal else 3
            span = 2 * r + 1
            for ln in range(lines):
                base = ln * line_step
                # 首像素窗口和（边界按最近像素延拓）
                acc = [0, 0, 0]
                for k in range(-r, r + 1):
                    idx = min(max(k, 0), n - 1)
                    p = base + idx * stride
                    acc[0] += src[p]
                    acc[1] += src[p + 1]
                    acc[2] += src[p + 2]
                for i in range(n):
                    p = base + i * stride
                    dst[p] = acc[0] // span
                    dst[p + 1] = acc[1] // span
                    dst[p + 2] = acc[2] // span
                    out_idx = min(max(i - r, 0), n - 1)
                    in_idx = min(max(i + r + 1, 0), n - 1)
                    po = base + out_idx * stride
                    pi = base + in_idx * stride
                    acc[0] += src[pi] - src[po]
                    acc[1] += src[pi + 1] - src[po + 1]
                    acc[2] += src[pi + 2] - src[po + 2]
            buf = dst
    return buf


def dim_rgb(buf, num=120, den=255):
    """RGB 字节串整体乘 num/den（按 256 拆 3 路步长切片，避免逐像素 Python 循环）。"""
    out = bytearray(len(buf))
    lut = bytes((i * num) // den for i in range(256))
    out[0::3] = buf[0::3].translate(lut)
    out[1::3] = buf[1::3].translate(lut)
    out[2::3] = buf[2::3].translate(lut)
    return out


def build_cover(main_surf, overlay_surf=None):
    """标题画面 -> 320×448 RGB 封面画布。"""
    S = ctypes.cast(main_surf, ctypes.POINTER(Surface)).contents
    w, h = S.w, S.h

    # 背景：先在缩小缓冲上做等比例半径的盒模糊再放大（盒模糊是线性算子，先模糊后放大
    # 与放大后大半径模糊等价，但计算量降到约 1/64），再压暗铺底。
    s_cover = max(W / float(w), H / float(h))
    cw = max(W, int(round(w * s_cover)))
    ch = max(H, int(round(h * s_cover)))
    sf = 0.125
    sw, sh = max(8, int(round(cw * sf))), max(8, int(round(ch * sf)))
    tiny = scale_surface(main_surf, sw, sh)
    if not tiny:
        return None
    r_small = max(1, int(round(12 * (sw / float(cw)))))
    # 直接在紧凑 RGB 缓冲上做可分离小盒模糊（像素数已缩小 64 倍）
    raw_tiny = surface_rgb_compact(tiny, sw, sh)
    _sdl.SDL_FreeSurface(tiny)
    if not raw_tiny:
        return None
    blurred = box_blur_rgb_sized(raw_tiny, sw, sh, r=r_small, passes=2)
    # 最近邻放大回封面裁剪尺寸（与 scale_surface 的 SDL_UpperBlitScaled 最近邻一致）
    out = upscale_nearest_rgb(blurred, sw, sh, cw, ch)
    ox = (cw - W) // 2
    oy = (ch - H) // 2
    out = crop_rgb(out, cw, ox, oy, W, H)
    out = dim_rgb(out, 120, 255)

    # 主体：等比 fit 到 320×448 居中。
    s_fit = min(W / float(w), H / float(h))
    tw = max(1, int(round(w * s_fit)))
    th = max(1, int(round(h * s_fit)))
    main_s = scale_surface(main_surf, tw, th)
    if main_s:
        mw, mh, mpx = surface_rgba(main_s)
        _sdl.SDL_FreeSurface(main_s)
        paste_rgba(out, mpx, mw, mh, (W - mw) // 2, (H - mh) // 2)

    # 可选的前景标题图（VX Ace 的 Titles2）：按同一比例缩小后居中叠加。
    if overlay_surf:
        O = ctypes.cast(overlay_surf, ctypes.POINTER(Surface)).contents
        ow = max(1, int(round(O.w * s_fit)))
        oh = max(1, int(round(O.h * s_fit)))
        ov_s = scale_surface(overlay_surf, ow, oh)
        if ov_s:
            ww, hh, opx = surface_rgba(ov_s)
            _sdl.SDL_FreeSurface(ov_s)
            paste_rgba(out, opx, ww, hh, (W - ww) // 2, (H - hh) // 2)
    return out


# ---------------- 游戏数据源（文件夹 / zip） ----------------
class Source:
    """统一读取文件夹或 zip 内的文件。key 为小写相对路径。"""

    def __init__(self, path):
        self.path = path
        self.zip = None
        self.files = {}
        if zipfile.is_zipfile(path):
            self.zip = zipfile.ZipFile(path)
            for info in self.zip.infolist():
                if info.is_dir():
                    continue
                name = info.filename.replace("\\", "/").lstrip("./")
                self.files.setdefault(name.lower(), ("zip", info))
        else:
            for dp, dns, fns in os.walk(path):
                for fn in fns:
                    ab = os.path.join(dp, fn)
                    rel = os.path.relpath(ab, path).replace("\\", "/")
                    self.files.setdefault(rel.lower(), ("file", ab))

    def close(self):
        if self.zip:
            self.zip.close()

    def find(self, rel):
        """按相对路径找文件；zip 里可能带一层顶层目录，用后缀匹配。"""
        key = rel.lower().lstrip("./")
        ref = self.files.get(key)
        if ref:
            return ref
        suffix = "/" + key
        best = None
        best_len = None
        for k, v in self.files.items():
            if k.endswith(suffix):
                if best is None or len(k) < best_len:
                    best, best_len = v, len(k)
        return best

    def read(self, ref):
        kind, obj = ref
        if kind == "file":
            with open(obj, "rb") as f:
                return f.read()
        with self.zip.open(obj) as f:
            return f.read()

    def open_ref(self, ref):
        kind, obj = ref
        if kind == "file":
            return open(obj, "rb")
        return self.zip.open(obj)

    def keys(self):
        return list(self.files.keys())


def find_suffix(keys, rel):
    key = rel.lower().lstrip("./")
    if key in keys:
        return key
    suffix = "/" + key
    best = None
    for k in keys:
        if k.endswith(suffix) and (best is None or len(k) < len(best)):
            best = k
    return best


# ---------------- RGSSAD 加密档案只读解析 ----------------
def _u32(b):
    return struct.unpack("<I", b)[0]


class RGSSArchive:
    """支持 rgss3a（v3）与 rgssad/rgss2a（v1/v2）的只读索引 + 解密。"""

    def __init__(self, stream):
        self.f = stream
        self.f.seek(0)
        magic = self.f.read(8)
        if len(magic) < 8 or magic[:6] != b"RGSSAD":
            raise ValueError("not RGSSAD")
        ver = magic[7]
        self.version = ver
        self.entries = {}
        if ver == 3:
            self._index_v3()
        elif ver in (1, 2):
            self._index_v12()
        else:
            raise ValueError("unsupported RGSSAD version %d" % ver)

    def _index_v3(self):
        f = self.f
        raw = f.read(4)
        if len(raw) < 4:
            return
        key = (_u32(raw) * 9 + 3) & 0xFFFFFFFF
        while True:
            b = f.read(16)
            if len(b) < 16:
                break
            off, size, sub, nlen = [x ^ key for x in struct.unpack("<IIII", b)]
            if off == 0:
                break
            nb = f.read(nlen)
            out = bytearray()
            for i in range(0, len(nb), 4):
                w = nb[i:i + 4]
                val = _u32(w.ljust(4, b"\x00")) ^ key
                out.extend(struct.pack("<I", val)[:len(w)])
            name = out.decode("utf-8", "replace").replace("\\", "/")
            self.entries[name.lower()] = (name, off, size, sub)

    def _index_v12(self):
        f = self.f
        key = 0xDEADCAFE
        while True:
            b = f.read(4)
            if len(b) < 4:
                break
            nlen = _u32(b) ^ key
            key = (key * 7 + 3) & 0xFFFFFFFF
            if nlen <= 0 or nlen > 4096:
                break
            nb = f.read(nlen)
            out = bytearray()
            for byte in nb:
                out.append(byte ^ (key & 0xFF))
                key = (key * 7 + 3) & 0xFFFFFFFF
            name = out.decode("utf-8", "replace").replace("\\", "/")
            b = f.read(4)
            if len(b) < 4:
                break
            size = _u32(b) ^ key
            key = (key * 7 + 3) & 0xFFFFFFFF
            sub = key
            pos = f.tell()
            self.entries[name.lower()] = (name, pos, size, sub)
            f.seek(size, os.SEEK_CUR)

    def read(self, key):
        name, off, size, sub = self.entries[key]
        f = self.f
        f.seek(off)
        data = f.read(size)
        if len(data) < size:
            raise IOError("truncated archive entry %s" % name)
        return self._decrypt(data, sub)

    @staticmethod
    def _decrypt(data, sub):
        out = bytearray(len(data))
        k = sub
        for i in range(0, len(data), 4):
            chunk = data[i:i + 4]
            val = _u32(chunk.ljust(4, b"\x00")) ^ k
            out[i:i + len(chunk)] = struct.pack("<I", val)[:len(chunk)]
            k = (k * 7 + 3) & 0xFFFFFFFF
        return bytes(out)

    def read_head(self, key, n=64):
        """只读并解密条目前 n 字节（读 PNG/JPG 宽高时避免整图解密，大幅提速）。"""
        name, off, size, sub = self.entries[key]
        take = min(size, int(n))
        if take <= 0:
            return b""
        self.f.seek(off)
        data = self.f.read(take)
        return self._decrypt(data, sub)


# ---------------- 读取 System 里的标题图名 ----------------
def _rlong(b, i):
    c = b[i]
    i += 1
    if c == 0:
        return 0, i
    if c > 4 and c < 128:
        return c - 5, i
    if c > 127:
        c -= 256
    if c > 4:
        return c - 5, i
    if c < -4:
        return c + 5, i
    if c > 0:
        return int.from_bytes(b[i:i + c], "little"), i + c
    n = -c
    return int.from_bytes(b[i:i + n], "little", signed=True), i + n


def _string_after(b, pos):
    if pos < len(b) and b[pos:pos + 1] == b"I":
        pos += 1
    if pos >= len(b) or b[pos:pos + 1] != b'"':
        return None
    pos += 1
    n, pos = _rlong(b, pos)
    if 0 <= n <= 1024 and pos + n <= len(b):
        return b[pos:pos + n].decode("utf-8", "replace")
    return None


def parse_title_names(system_data):
    """从 System.rvdata2 / System.rxdata 里读 title1 / title2 / title_name。"""
    res = {}
    for key, field in ((b"@title1_name", "title1"),
                       (b"@title_name", "xp"),
                       (b"@title2_name", "title2")):
        idx = system_data.find(key)
        if idx < 0:
            continue
        val = _string_after(system_data, idx + len(key))
        if val:
            res[field] = val
    return res


# ---------------- 定位并提取标题画面 ----------------
def load_system_data(src, archive):
    for rel in SYSTEM_FILES:
        ref = src.find(rel)
        if ref:
            return src.read(ref)
    if archive:
        keys = list(archive.entries.keys())
        for rel in SYSTEM_FILES:
            k = find_suffix(keys, rel)
            if k:
                return archive.read(k)
    return None


def extract_image(src, archive, rel_no_ext):
    """在散装文件或加密档案里找 <rel_no_ext>.<ext>，返回字节或 None。"""
    for ext in EXTS:
        rel = rel_no_ext + ext
        ref = src.find(rel)
        if ref:
            return src.read(ref)
        if archive:
            k = find_suffix(list(archive.entries.keys()), rel)
            if k:
                return archive.read(k)
    return None


def extract_by_name(src, archive, folder, name):
    if not name:
        return None
    name = name.replace("\\", "/")
    if "/" in name:
        bases = [name]
    else:
        bases = [folder.rstrip("/") + "/" + name]
        stem, ext = os.path.splitext(name)
        if ext:
            bases.append(folder.rstrip("/") + "/" + stem)
    for base in bases:
        data = extract_image(src, archive, base)
        if data:
            return data
    return None


# ---------------- 四级取图链 ----------------
def image_wh(data):
    """从图片字节头解析 (w, h)，支持 PNG / BMP / JPG；失败返回 (0, 0)。无需解码整图。"""
    if not data or len(data) < 24:
        return 0, 0
    if data[:4] == b"\x89PNG":
        return struct.unpack(">II", data[16:24])
    if data[:2] == b"BM" and len(data) >= 26:
        w, h = struct.unpack("<ii", data[18:26])
        return w, abs(h)
    if data[:2] == b"\xff\xd8":
        i = 2
        n = len(data)
        while i + 9 < n:
            if data[i] != 0xFF:
                i += 1
                continue
            marker = data[i + 1]
            i += 2
            if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                continue
            seglen = struct.unpack(">H", data[i:i + 2])[0]
            if marker in (0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7,
                          0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF) and i + 7 <= n:
                h, w = struct.unpack(">HH", data[i + 3:i + 7])
                return w, h
            if seglen < 2:
                break
            i += seglen
    return 0, 0


def rtp_engines_dir(rg):
    name = {1: "XP", 2: "VX", 3: "VXAce"}.get(rg, "VXAce")
    dirs = []
    for base in ("/run/sd2/roms/rpgss/_rtp", "/data/roms/rpgss/_rtp"):
        d = os.path.join(base, name)
        if os.path.isdir(d):
            dirs.append(d)
    return dirs


def read_rtp_image(rg, folders, name):
    """在本地展开的 RTP 目录里找 <folder>/<name>（stem 大小写不敏感）并返回字节。"""
    if not name:
        return None
    base_name = os.path.basename(name.replace("\\", "/"))
    stem, ext = os.path.splitext(base_name)
    for d in rtp_engines_dir(rg):
        for folder in folders:
            # folders 统一传相对于 RTP 引擎根目录的路径（如 Graphics/Titles1）
            gdir = os.path.join(d, folder)
            if not os.path.isdir(gdir):
                continue
            try:
                entries = os.listdir(gdir)
            except OSError:
                continue
            # 先精确文件名匹配，再按去扩展名 stem 匹配
            for fn in entries:
                if ext and fn.lower() == base_name.lower():
                    try:
                        with open(os.path.join(gdir, fn), "rb") as f:
                            return f.read()
                    except OSError:
                        pass
            for fn in sorted(entries):
                f_stem, f_ext = os.path.splitext(fn)
                if f_ext.lower() in EXTS and f_stem.lower() == stem.lower():
                    try:
                        with open(os.path.join(gdir, fn), "rb") as f:
                            return f.read()
                    except OSError:
                        pass
    return None


def is_pure_rtp_path(k):
    """路径里是否属于游戏包内附带的纯 RTP 库目录（如 RGSS/、RGSS2/、RGSS3/），
    挑游戏自定义背景时优先避开这些通用素材目录。"""
    parts = k.split("/")
    for seg in parts[:-2]:
        if seg in ("rgss", "rgss2", "rgss3", "rtp", "_rtp", "pocketrm-rtp"):
            return True
    return False


def iter_scripts_sources(src, archive):
    """读取 Scripts.rvdata2/.rvdata/.rxdata 并提取脚本源码列表（容错失败返回 []）。"""
    raw = None
    for rel in ("data/scripts.rvdata2", "data/scripts.rvdata", "data/scripts.rxdata"):
        ref = src.find(rel)
        if ref:
            raw = src.read(ref)
            break
        if archive:
            k = find_suffix(list(archive.entries.keys()), rel)
            if k:
                raw = archive.read(k)
                break
    if not raw or raw[:2] != b"\x04\x08":
        return []
    try:
        data = raw
        pos = 2
        syms = []

        def ri():
            nonlocal pos
            c = data[pos]
            pos += 1
            if c == 0:
                return 0
            if 5 < c < 128:
                return c - 5
            if c < 5:
                n = c
                v = int.from_bytes(data[pos:pos + n], "little")
                pos += n
                return v
            if c >= 251:
                n = 256 - c
                v = int.from_bytes(data[pos:pos + n], "little")
                pos += n
                return v - (1 << (8 * n))
            return c - 251

        def ro(depth=0):
            nonlocal pos
            if depth > 8:
                raise ValueError("deep")
            t = data[pos:pos + 1]
            pos += 1
            if t == b"0":
                return None
            if t in (b"T", b"F"):
                return t == b"T"
            if t == b"i":
                return ri()
            if t in (b'"', b"S"):
                n = ri()
                s = data[pos:pos + n]
                pos += n
                return s
            if t == b"I":
                o = ro(depth + 1)
                cnt = ri()
                for _ in range(cnt):
                    ro(depth + 1)
                    ro(depth + 1)
                return o
            if t == b":":
                n = ri()
                s = data[pos:pos + n]
                pos += n
                syms.append(s)
                return s
            if t == b";":
                return syms[ri()]
            if t == b"[":
                n = ri()
                return [ro(depth + 1) for _ in range(n)]
            raise ValueError("tag %r" % t)

        arr = ro()
        out = []
        for e in arr:
            if isinstance(e, list) and len(e) >= 3 and isinstance(e[2], bytes):
                try:
                    out.append(zlib.decompress(e[2]).decode("utf-8", "ignore"))
                except Exception:
                    pass
        return out
    except Exception:
        return []


def _try_extract_any(src, archive, rel_paths):
    """按给定相对路径列表在散装/加密档案里找图（带目录后缀匹配）。"""
    for rel in rel_paths:
        rel = rel.replace("\\", "/").strip().lstrip("/")
        if not rel.lower().startswith("graphics/"):
            continue
        stem = os.path.splitext(rel)[0]
        data = extract_image(src, archive, stem)
        if data:
            return data
    return None


def _extract_method_bodies(code, method_name):
    """粗略切出 def <method_name> ... end 的代码体，避免把整个脚本的图片字符串混在一起。"""
    out = []
    lines = code.splitlines()
    for i, l in enumerate(lines):
        if re.match(r"\s*def\s+%s\b" % re.escape(method_name), l):
            depth = 0
            body = []
            for j in range(i, min(len(lines), i + 160)):
                s = lines[j]
                if re.match(r"\s*(def|if|unless|case|while|until|for|begin|class|module)\b", s) and not re.search(r"\b(then|end)\b", s):
                    depth += 1
                elif re.match(r"\s*(do|begin)\b", s) and not re.search(r"\bend\b", s):
                    depth += 1
                body.append(s)
                if re.search(r"\bend\b", s) and not s.strip().startswith("end") and (" do " in s or s.strip().endswith("do") or "if " in s):
                    pass
                if re.match(r"\s*end\b", s):
                    depth -= 1
                    if depth <= 0:
                        break
            out.append("\n".join(body))
    return out


def pick_custom_background(src, archive):
    """第三级：title1 为空或标准路径找不到时的静态兜底（只认标题脚本明确指定的图片，
    绝不挑「面积最大的图」或随机 RTP 背景凑数——那些往往只是漩涡/光圈特效贴图）。
    找不到返回 None，交给第四级「游戏内实机抓真实标题画面」生成永久真封面。
    返回 (bytes, conf='low') 或 (None, 'none')。
    """
    srcs = iter_scripts_sources(src, archive)
    re_full = re.compile(r"[\"']((?:\./)?Graphics/(?:Titles1|Pictures|Parallaxes|System)/[^\"'\n]+?)[\"']")
    re_cache = re.compile(r"Cache\.(?:picture|parallax|title1)\(\s*[\"']([^\"'\n]+)[\"']")

    # 先从 Scene_Title 的 create_background / create_foreground 方法体里找明确路径
    paths = []
    for code in srcs:
        if "Scene_Title" not in code and "create_background" not in code:
            continue
        bodies = _extract_method_bodies(code, "create_background") + \
            _extract_method_bodies(code, "create_foreground")
        for b in bodies:
            for m in re_full.finditer(b):
                p = m.group(1)
                if not p.lower().endswith(EXTS):
                    p = os.path.splitext(p)[0]
                paths.append(p)
            for m in re_cache.finditer(b):
                n = m.group(1)
                for d in ("Graphics/Pictures", "Graphics/Parallaxes", "Graphics/Titles1"):
                    paths.append(d + "/" + n)
    # 其次匹配文件名里明确带 title/logo 的引用
    for code in srcs:
        if "Scene_Title" not in code:
            continue
        for m in re_full.finditer(code):
            p = m.group(1)
            base = os.path.basename(p).lower()
            if any(w in base for w in ("title", "logo")):
                paths.append(os.path.splitext(p)[0])

    seen = set()
    ordered = []
    for p in paths:
        if p not in seen:
            seen.add(p)
            ordered.append(p)
    img = _try_extract_any(src, archive, ordered[:80])
    if img and image_wh(img)[0] >= 320:
        return img
    return None


def pick_title_images(src, archive, tnames, rg=3):
    """四级取图链（前三层静态，第四层实机抓图由补丁负责）。
    返回 (main_bytes, overlay_bytes|None, conf)，conf 为 'high' / 'low' / 'none'。
    """
    t1 = tnames.get("title1") or tnames.get("xp")
    t2 = tnames.get("title2")

    if rg == 1:
        folders = ["Graphics/Titles", "Graphics/Titles1", "Graphics/Pictures"]
    elif rg == 2:
        folders = ["Graphics/System", "Graphics/Titles", "Graphics/Titles1"]
    else:
        folders = ["Graphics/Titles1"]

    # 第 1 级：包内标准标题图（按 System 里的 title1 名）
    main = None
    overlay = None
    if t1:
        for folder in folders:
            main = extract_by_name(src, archive, folder, t1)
            if main:
                break
    if t2:
        overlay = extract_by_name(src, archive, "Graphics/Titles2", t2)
    if main:
        return main, overlay, "high"

    # 第 2 级：包内没有 Titles 目录但标题图名非空（如小红帽 Fountain+Leaves）→ 本地 _rtp 补图
    if t1:
        rtp_main = read_rtp_image(rg, folders, t1)
        if rtp_main:
            if not overlay and t2:
                overlay = read_rtp_image(rg, ["Graphics/Titles2", "Graphics/System"], t2)
            return rtp_main, overlay, "high"

    # 第 3 级：自定义标题脚本明确指定了背景图路径时用它（标 .guess，首次实机运行会再抓升级）
    bg = pick_custom_background(src, archive)
    if bg:
        if not overlay and t2:
            overlay = extract_by_name(src, archive, "Graphics/Titles2", t2)
        return bg, overlay, "low"
    # 静态确实没有现成标题图：如实返回 none，由第四级游戏内实机抓标题画面兜底
    return None, None, "none"


def find_title(source_path):
    """打开游戏（文件夹或 zip），返回 (main_bytes, overlay_bytes|None, conf)。"""
    src = Source(source_path)
    arc_file = None
    archive = None
    try:
        arc_rel = None
        for rel in ARCHIVES:
            if src.find(rel):
                arc_rel = rel
                break
        if arc_rel:
            ref = src.find(arc_rel)
            try:
                arc_file = src.open_ref(ref)
                archive = RGSSArchive(arc_file)
            except Exception:
                if arc_file:
                    arc_file.close()
                arc_file = None
                archive = None
        sysdata = load_system_data(src, archive)
        tnames = parse_title_names(sysdata) if sysdata else {}
        rg = 3
        if engine_probe is not None:
            ini = ""
            iref = src.find("game.ini")
            if iref:
                ini = engine_probe.decode_ini(src.read(iref))
            eres = engine_probe.probe(list(src.files.keys()), ini)
            if eres.get("rg") in (1, 2, 3):
                rg = eres["rg"]
        return pick_title_images(src, archive, tnames, rg)
    finally:
        if arc_file:
            try:
                arc_file.close()
            except Exception:
                pass
        src.close()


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


def compose_snap(in_png, out_png):
    """把游戏内补丁抓取的原始截图合成为标准 320×448 封面并清掉 .guess 标记。"""
    if not init_sdl():
        print("SDL2_image unavailable for --compose-snap", file=sys.stderr)
        return 1
    try:
        with open(in_png, "rb") as f:
            data = f.read()
    except OSError:
        return 1
    main_surf = load_surface(data)
    if not main_surf:
        return 1
    try:
        buf = build_cover(main_surf, None)
    finally:
        _sdl.SDL_FreeSurface(main_surf)
    if not buf:
        return 1
    os.makedirs(os.path.dirname(out_png), exist_ok=True)
    write_png(out_png, buf)
    guess_mark = out_png + ".guess"
    if os.path.exists(guess_mark):
        try:
            os.unlink(guess_mark)
        except OSError:
            pass
    print("composed:", out_png)
    return 0


def process(stem, path, root, force, dry):
    dst = cover_dst(root, stem)
    # 已有高置信封面（手动放的或实机抓图生成的）不覆盖；只有缺封面或低置信封面且 force 时重做
    if not force and os.path.isfile(dst):
        return "skip"
    if dry:
        return "would"
    main_b, overlay_b, conf = find_title(path)
    if not main_b:
        return "none"
    main_surf = load_surface(main_b)
    if not main_surf:
        return "fail"
    overlay_surf = load_surface(overlay_b) if overlay_b else None
    try:
        buf = build_cover(main_surf, overlay_surf)
    finally:
        _sdl.SDL_FreeSurface(main_surf)
        if overlay_surf:
            _sdl.SDL_FreeSurface(overlay_surf)
    if not buf:
        return "fail"
    try:
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        write_png(dst, buf)
        target = dst
    except OSError:
        target = fallback_dst(stem)
        write_png(target, buf)
    guess_mark = target + ".guess"
    try:
        if conf == "low":
            with open(guess_mark, "w") as f:
                f.write("low-confidence background guess; replaced on first title capture\n")
        elif os.path.exists(guess_mark):
            os.unlink(guess_mark)
    except OSError:
        pass
    return "made" if conf == "high" else "made-low"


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
    if "--compose-snap" in args:
        i = args.index("--compose-snap")
        if len(args) < i + 3:
            return 2
        return compose_snap(args[i + 1], args[i + 2])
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
        print("SDL2_image unavailable", file=sys.stderr)
        return 1

    made = made_low = skipped = would = failed = notitle = 0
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
        elif r == "made-low":
            made_low += 1
            print("made-guess:", stem + ".png")
        elif r == "skip":
            skipped += 1
        elif r == "none":
            notitle += 1
            print("no-title:", stem)
        elif r == "fail":
            failed += 1
            print("FAIL", stem, "title image decode failed", file=sys.stderr)
        else:
            would += 1
            print("would:", stem + ".png")
    print("done: made=%d made-low=%d skipped=%d no-title=%d would=%d failed=%d" %
          (made, made_low, skipped, notitle, would, failed))
    return 0


if __name__ == "__main__":
    sys.exit(main())