# PocketRM（BananaOS / RG DS Plus · RPG Maker XP/VX/VX Ace 运行时）· v0.1.1

> 英文说明见 [README.md](README.md)；版本记录见 [CHANGELOG.md](CHANGELOG.md)。

## 一、这是什么

PocketRM 是为 Anbernic RG DS Plus（RGDS，aarch64，BananaOS 0.8.1，1024×768 双屏，仅 KMSDRM、无 X11/Wayland）
做的 **RPG Maker XP / VX / VX Ace 游戏运行时 + 端口启动器**。引擎基于上游 **mkxp-z 2.4.2**（GLES 后端），
本包只包含运行时、适配脚本与构建配置，**不含任何游戏本体**。

- 上游引擎：<https://github.com/mkxp-z/mkxp-z>（commit `a8f9d9ee331034b7778d0f6c3a5603de8b87388f`，版本 2.4.2）
- 内置 Ruby 3.1.3p185；OpenAL-soft、SDL2_sound、theoraplay 内置静态编译
- 图形：OpenGL ES（SDL_OPENGL_ES_DRIVER=1，Panfrost GLES）；音频：ALSA

## 二、源码包目录结构

```
PocketRM-source/
├── README.zh-CN.md            # 本说明
├── BUILD.md                   # 交叉构建记录（工具链、选项、本地改动、产物清单）
├── THIRD_PARTY_NOTICES.md     # 第三方组件与许可清单
│
├── engine/                    # mkxp-z 上游源码（git archive 导出，未含构建期下载的子项目源码）
│   ├── src/  binding/  shader/  assets/  tests/
│   └── subprojects/           # 仅 *.wrap 与 packagefiles 补丁；子项目源码在构建时按 wrap 拉取
│
├── porting/                   # BananaOS 适配层（本项目原创脚本与配置）
│   ├── PocketRM.sh            # 端口菜单入口
│   ├── gameinfo.xml           # 端口条目（封面/描述）
│   ├── port.json              # 端口元数据（arch/aarch64、安装目录、封面）
│   ├── data/settings.json     # 启动器默认设置
│   ├── patches/README.txt     # 游戏补丁目录说明
│   ├── images/PocketRM.png    # 640×480 端口封面
│   └── scripts/
│       ├── pocketrm-run.sh     # 单游戏启动：识别 RGSS 版本、生成 mkxp.json、落存档
│       └── pocketrm-scan.sh   # 扫描 roms/rpgss 下可识别的游戏
│
├── build/                     # 交叉构建配置
│   ├── cross-aarch64.txt      # meson 交叉文件（aarch64 主机机、qemu exe_wrapper）
│   ├── env.sh                 # pkg-config / BASERUBY 环境
│   ├── build-config.sh        # meson setup 选项（GLES、内置 Ruby/OpenAL/Theora、禁用 X11/Wayland/Pulse）
│   └── reproduce.sh            # 一键复现构建脚本
│
└── patches/
    ├── 0001-theora-wrap-drop-source-hash.patch
    └── README.md
```

## 三、复现构建（x86_64 Linux 交叉编译主机）

### 1. 前置工具链

```bash
sudo apt install gcc-aarch64-linux-gnu g++-aarch64-linux-gnu binutils-aarch64-linux-gnu \
                 qemu-aarch64-static meson ninja-build pkg-config cmake ruby
```

### 2. aarch64 sysroot

把 ubuntu-ports jammy 的 arm64 运行库用 `dpkg -x` 解到 `/opt/sysroot-arm64`（zlib、ogg、vorbis、
freetype、pixman、physfs、libffi、uchardet、png、brotli、alsa、SDL2、SDL2_image 等），
并把默认交叉库/头目录链到 `/usr/aarch64-linux-gnu/{lib,include}`。具体清单与版本见 `BUILD.md`。

### 3. 编译

```bash
cd build
bash reproduce.sh
# 产物：build-arm64/mkxp-z.aarch64（相对于源码包根目录）
```

构建选项要点（与 `BUILD.md` 一致）：

- `gfx_backend=gles`、`cjk_fallback_font=true`、ALSA 音频
- 禁用 pulseaudio / pipewire / jack / oss / openssl / X11 / Wayland / libdecor / xkbcommon / dbus / ibus
- `openal_system=disabled`、`theora_system=disabled`（内置静态，避免拉libsndio / libcairo 传递依赖）
- `sdl_system=enabled`、`sdl_image_system=enabled`（运行时用掌机补丁版 SDL2，不打包）
- `ruby_system=disabled`（内置 Ruby 3.1.3）

### 4. 打包运行时

把编译出的 `mkxp-z` 放入 `porting/runtime/`，闭包私有库放入 `porting/runtime/lib/`，
按 `PocketRM-aarch64-port.zip` 的既有目录结构压缩；脚本保持 **LF 行尾**。

## 四、适配层行为说明

- **游戏目录**：`/run/sd2/roms/rpgss/<分类>/<游戏名>/`（SD2 优先）或 `/data/roms/rpgss/`。
- **RGSS 版本识别**：优先读 `Game.ini` 的 `Library=`（RGSS1xx/2xx/3xx），其次 `Game.rgss3a`。
- **存档路径**：跟随游戏所在卡落到 `roms/savestates/rpgss/<游戏ID>/data/`，经 `XDG_DATA_HOME` +
  `dataPathOrg/dataPathApp` 进入 SDL_GetPrefPath；不写进游戏目录。
- **补丁层**：`patches/` 经 mkxp.json 的 `patches` 数组以 PhysFS 附加路径注入，替代 overlayfs。
- **RTP 搜索**：`roms/rpgss/_rtp/{XP,VX,VXAce}`（可选）。

## 五、当前状态与未决项

- ✅ 交叉编译通过；qemu-user 下加载器依赖全部解析成功，可解析 `mkxp.json` / `Game.ini` 并走到 SDL 初始化。
- ⚠️ 无头虚拟机无 GPU，dummy 视频驱动无 OpenGL/EGL，建窗口失败属预期；Ruby/脚本层需真机
  KMSDRM + Panfrost GLES 实测。
- ⏳ 双屏下屏面板、启动器 UI、金手指属后续阶段，未在本包内实现。

## 六、许可

- 引擎 mkxp-z：**GPLv2+**（见 `engine/COPYING`）；本包未启用 openssl 选项。
- 适配层脚本与配置（`porting/`、`build/`、`patches/`）：MIT。
- 各静态/动态链接组件的许可与上游地址见 `THIRD_PARTY_NOTICES.md`。
- **本包不分发游戏本体、存档与日志**；玩家自备正版游戏。
