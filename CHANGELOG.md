# Changelog

本项目遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [0.1.1] - 2026-12-25

### 适配目标
- Anbernic RG DS Plus（RGDS，aarch64 / BananaOS 0.8.1，1024×768 双屏，仅 KMSDRM，无 X11/Wayland）。

### 引擎
- 基于上游 mkxp-z 2.4.2（commit `a8f9d9ee331034b7778d0f6c3a5603de8b87388f`，GLES 后端）。
- 内置 Ruby 3.1.3p185；OpenAL-soft、SDL2_sound、theoraplay 内置静态编译。
- 音频 ALSA；禁用 pulseaudio / pipewire / jack / oss / openssl / X11 / Wayland / libdecor / xkbcommon / dbus / ibus。

### 适配层
- `porting/`：端口入口、单游戏启动脚本、RGSS 版本识别、存档落点、RTP 与补丁层搜索约定、端口封面。
- `build/`：aarch64 交叉编译 meson 交叉文件、环境脚本、构建选项与一键复现脚本。
- `patches/`：theora wrap 源码哈希校验补丁。

### 已知限制
- 无头虚拟机无 GPU，窗口创建需真机 KMSDRM + Panfrost GLES 实测；Ruby/脚本层尚未在真机验证。
- 双屏下屏面板、启动器 UI、金手指属后续阶段，未在本版本实现。

### 产物
- `PocketRM-aarch64-port.zip`：运行时端口包（Release 附件，aarch64）。
- 源码归档：由本仓库 `v0.1.1` tag 经 `git archive` 生成（Release 附件）。
