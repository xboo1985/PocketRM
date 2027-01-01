# 第三方组件与许可清单

PocketRM 运行时链接的全部第三方组件。主程序为 mkxp-z（GPLv2+）；下列组件按其各自许可随包提供。

## 一、内置静态链接（编进主程序二进制）

| 组件 | 版本 | 许可 | 上游仓库 |
|---|---|---|---|
| mkxp-z | 2.4.2（commit a8f9d9e） | GPLv2+ | https://github.com/mkxp-z/mkxp-z |
| Ruby | 3.1.3p185 | BSD-2-Clause | https://github.com/ruby/ruby |
| OpenAL Soft | 1.24.3 | LGPL-2.0-or-later | https://github.com/kcat/openal-soft |
| SDL2_sound | 2.0.4 | zlib/libpng | https://github.com/icculus/SDL_sound |
| theoraplay | ec1aad1ee43592f216946cdc03b1ee4c4e1e2e59 | zlib | https://github.com/icculus/theoraplay |

## 二、随包私有动态库（runtime/lib，不使用掌机系统同名库）

| 组件 | 版本（Ubuntu jammy arm64） | 许可 | 上游仓库 |
|---|---|---|---|
| libogg | 1.3.5 | BSD-3-Clause | https://xiph.org/ogg/ |
| libvorbis | 1.3.7 | BSD-3-Clause | https://xiph.org/vorbis/ |
| libvorbisfile | 1.3.7 | BSD-3-Clause | https://xiph.org/vorbis/ |
| FreeType | 2.11.1 | FTL (FreeType Project License) | https://freetype.org/ |
| Pixman | 0.40.0 | MIT | https://gitlab.freedesktop.org/pixman/pixman |
| PHYSFS | 3.0.2 | zlib | https://github.com/icculus/physfs |
| libffi | 3.4.2 | MIT | https://github.com/libffi/libffi |
| uchardet | 0.0.7 | MPL-1.1 | https://github.com/freedesktop/uchardet |
| libpng | 1.6.37 | libpng License | https://libpng.org/ |
| brotli | 1.0.9 | MIT | https://github.com/google/brotli |

## 三、由掌机系统提供（本包不打包、不随源码分发）

| 组件 | 说明 |
|---|---|
| SDL2 2.32（BananaOS 双屏补丁版） | 视频/输入/事件后端；运行时由 `/usr/lib64` 加载 |
| SDL2_image 2.0.8 | 图像解码；运行时由 `/usr/lib64` 加载 |
| glibc / libm / libgcc_s / libstdc++ / zlib / ALSA 等 | 系统基础库 |

## 四、随包内置字体（`apps/pocketrm/fonts/`）

| 组件 | 说明 | 许可 | 上游仓库 |
|---|---|---|---|
| Noto Sans SC Medium（思源黑体） | 启动器默认界面字体，文件 `NotoSansSC-Medium.otf`，完整许可文本见同目录 `OFL.txt` | SIL Open Font License 1.1 | https://github.com/notofonts/noto-cjk |

## 五、源码出处说明

- `engine/` 目录来自上游 mkxp-z 仓库的 `HEAD` 快照（`git archive`），未混入本机构建产物。
- `subprojects/` 下仅保留 meson wrap 声明（`*.wrap`）与 wrapdb 补丁（`packagefiles/`）；
  子项目源码在交叉构建时按 wrap 声明从各自上游拉取，不在本源码包内重复打包。
- 本项目对上游的本地改动记录在 `patches/`，构建环境侧的处置记录见 `BUILD.md`。
