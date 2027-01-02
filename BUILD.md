# PocketRM 交叉构建记录（2026-12-25，第二版）

主机：Ubuntu 22.04 x86_64（云主机，2 核 / 4 GB）
目标：aarch64 / glibc ≤ 2.35 / OpenGL ES（Panfrost KMSDRM）
引擎：mkxp-z 2.4.2（commit a8f9d9e），内置 Ruby 3.1.3p185

## 工具链
- gcc-aarch64-linux-gnu 11.4（Ubuntu jammy cross）
- sysroot：/opt/sysroot-arm64，ubuntu-ports jammy 的 arm64 .deb 用 dpkg -x 解出
- exe_wrapper：qemu-aarch64-static -L /usr/aarch64-linux-gnu
- 交叉默认库/头目录：/usr/aarch64-linux-gnu/{lib,include}（软链到 sysroot）

## 关键构建选项（meson）
gfx_backend=gles, cjk_fallback_font=true, alsa=enabled,
pulseaudio/pipewire/jack/oss=disabled, openssl=disabled, angle=disabled,
sdl_system=enabled, sdl_image_system=enabled（用掌机补丁版 SDL2/SDL2_image，不打包）,
sdl_ttf_system=disabled, sdl_sound_system=disabled（内置静态编译）,
freetype/zlib/iconv/ogg/vorbis/physfs/pixman/libffi/libyaml/uchardet/xxhash/libdrm = system,
**openal_system=disabled（内置 openal-soft 静态）, theora_system=disabled（内置 theoraplay 静态）**,
ruby_system=disabled（内置 Ruby 3.1.3）, b_lundef=false

## 为什么改内置 OpenAL/Theora（第二版调整）
第一版用系统 jammy 包时：
- libopenal1 传递依赖 libsndio.so.7；
- libtheoradec0 传递依赖 libcairo.so.2（连带 X11/fontconfig 一整串），掌机上都没有。
改为内置静态后，二进制 DT_NEEDED 不再出现 libopenal / libtheoradec，缺库链彻底消失。

## 对源码/环境的本地改动
1. src/src/meson.build：MKXPZ_ALCDEVICE 保持上游默认 ALCdevice（内置 openal-soft 头是
   `typedef struct ALCdevice ALCdevice`；第一版为系统 OpenAL 头改过的 ALCdevice_struct 已回退）。
2. sysroot 侧覆盖 SDL2 2.28.1 头文件（系统 SDL2 头 2.0.20 缺 SDL_HINT_VIDEODRIVER），
   保留 Debian 的 SDL_config.h / _real_SDL_config.h。
3. subprojects/theora.wrap：去掉与 Ubuntu orig tarball 不匹配的 source_hash 校验，
   源码包取自 aliyun ubuntu-ports 镜像。

4. （v0.2.13）打 `patches/0002-sdl_ttf-prefer-windows-unicode-charmap.patch` 到
   `src/subprojects/SDL_ttf-release-2.0.18/SDL_ttf.c`：优先选 Windows Unicode (3,1)
   cmap，避免残缺 Apple Unicode (0,3) 子表导致中文标点变方块；仅增量重编 SDL_ttf 与链接。

## 产物
runtime/mkxp-z（strip-unneeded 后 ~19.4 MB，RUNPATH=$ORIGIN/lib）
+ 11 个私有 .so（runtime/lib）：
libphysfs.so.1、libogg.so.0、libvorbis.so.0、libvorbisfile.so.3、libfreetype.so.6、
libpixman-1.so.0、libuchardet.so.0、libffi.so.8、libpng16.so.16、
libbrotlidec.so.1、libbrotlicommon.so.1

> 打包防呆：自 v0.3.5 起，`packaging/build-package.sh` 会强制检查 `runtime/lib` 下存在 `.so*` 私有库并在打 zip 后复核；若运行时目录只有 `mkxp-z` 而 `lib/` 为空或缺库会直接报错退出（修复 v0.3.4 漏 11 个 `.so` 静默出包的问题）。

DT_NEEDED 交由掌机系统侧：libc/libm/libgcc_s/libstdc++/libz/ld-linux、
libSDL2-2.0.so.0、libSDL2_image-2.0.so.0。
GLIBC 要求最高 2.35（掌机 glibc 2.41，前向兼容）。

## 本地虚拟机（qemu-user）测试结论
- 加载器：aarch64 二进制在 qemu-aarch64-static 下全部 NEEDED 解析成功，无 not found。
- 启动：可解析 mkxp.json / Game.ini，走到 SDL_Init 与窗口创建阶段。
- 阻断点（预期内）：headless 虚拟机无 GPU，dummy 视频驱动无 OpenGL/EGL，
  窗口创建报 “OpenGL support is either not configured in SDL …”，引擎退出。
- Ruby/脚本层在窗口创建之后启动，VM 无法验证；需真机 KMSDRM + Panfrost GLES 实测。

## 复现构建
bash build-config.sh   # 会清空 build-arm64 重新 configure + ninja
打包见 staging/PocketRM 目录结构；zip 顶层保留 PocketRM/ 目录。
