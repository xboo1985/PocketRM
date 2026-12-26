# 本地补丁记录

相对上游 mkxp-z 2.4.2（commit a8f9d9e）的改动。

## 0001-theora-wrap-drop-source-hash.patch

- 文件：`engine/subprojects/theora.wrap`
- 改动：删除与 Ubuntu orig tarball 不匹配的 `source_hash` 校验行。
- 原因：交叉构建机直连 `archive.ubuntu.com` 被代理拦截；源码包从 aliyun ubuntu-ports 镜像获取，
  哈希与 wrap 内记录不一致会导致 meson 拒绝解包。去掉该校验后，wrap 仍保留原始下载地址与补丁目录。
- 备注：本构建 `theora_system=disabled`，theoraplay 内置静态解码；该 wrap 仅作为声明保留。

## 构建环境侧处置（非源码补丁，见 BUILD.md）

1. sysroot 内 SDL2 头覆盖为 2.28.1（系统 2.0.20 头缺 `SDL_HINT_VIDEODRIVER`），保留 Debian 的
   `SDL_config.h` / `_real_SDL_config.h`。
2. Ruby 扩展 fiddle 编译期缺 `ffi.h`：交叉头目录补入 `ffi.h` / `ffitarget.h` 绕过。
3. SDL2_sound wrap 的 meson.build 中硬编码 `-I/usr/include` 路径在交叉环境不适用；
   实际由交叉编译器默认 sysroot 头目录解析 SDL2 头。

## 0002-sdl_ttf-prefer-windows-unicode-charmap.patch

- 文件：`subprojects/SDL_ttf-release-2.0.18/SDL_ttf.c`（meson wrap 下载的 SDL_ttf 2.0.18 源码）
- 改动：`TTF_OpenFontIndexDPIRW` 的字符映射选择改为先独占查找 Windows Unicode BMP
  `(3,1)`，再进入原有 `(3,0)/(2,1)/(0,*)` 兜底循环。
- 原因：部分中文字体（如《Zakuzakuactors.ver1.87》的 `RPG.ttf`）的 Apple Unicode `(0,3)`
  子表残缺（只有 7485 条，缺全部标点/ASCII/假名），且排在 `(3,1)` 完整表（28969 条）之前。
  原逻辑把 `platform_id == 0` 和 `(3,1)` 放在同一轮循环里先到先得，选中残缺表后标点
  渲染为 .notdef 方块。修复后引擎统一优先使用完整的 `(3,1)` 表。
- 应用方式：给 `pocketrm-build/src/subprojects/SDL_ttf-release-2.0.18/SDL_ttf.c` 打此补丁后
  增量编译并重新链接 `mkxp-z.aarch64`（v0.2.13 起已内置进 `runtime/mkxp-z`）。
