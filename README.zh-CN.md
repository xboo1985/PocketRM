# PocketRM

**RPG Maker XP / VX / VX Ace 运行时 + 端口启动器，面向 Anbernic RG DS Plus（RGDS，aarch64 / BananaOS 0.8.1）。**

![PocketRM](porting/images/PocketRM.png)

| 项 | 内容 |
|---|---|
| 版本 | **0.1.1** |
| 引擎 | 上游 [mkxp-z](https://github.com/mkxp-z/mkxp-z) 2.4.2（commit `a8f9d9ee`，OpenGL ES 后端） |
| 内置运行时 | Ruby 3.1.3p185；OpenAL-soft、SDL2_sound、theoraplay 内置静态编译 |
| 目标机型 | RG DS Plus，1024×768 双屏，仅 KMSDRM（无 X11/Wayland），ALSA 音频 |
| 状态 | 🔧 首个公开版本；引擎已交叉编译并通过 qemu-user 依赖校验，真机图形/脚本层待实测 |

> 本仓库只包含运行时、适配脚本与构建配置，**不含任何游戏本体、存档或日志**。请自备正版游戏。

英文说明见 [README.md](README.md) · 版本记录见 [CHANGELOG.md](CHANGELOG.md) · 构建记录见 [BUILD.md](BUILD.md)

---

## 一、简介

PocketRM 把 RPG Maker **XP / VX / VX Ace** 的游戏文件夹放到掌机卡里，经 BananaOS 端口菜单启动即可运行。引擎基于 mkxp-z（C++ / MRI Ruby，GLES 渲染），本仓库围绕这台无 X11/Wayland 的 KMSDRM 掌机做了裁剪适配：

- 图形：OpenGL ES（`SDL_OPENGL_ES_DRIVER=1`，Panfrost GLES）
- 音频：ALSA；禁用 PulseAudio / PipeWire / JACK / OSS
- 依赖：OpenAL、theoraplay 改为内置静态，避免拉入 `libsndio` / `libcairo` 等掌机上缺失的传递依赖
- 运行时复用掌机系统 SDL2（双屏补丁版）与 SDL2_image，不随包打包

## 二、功能现状

### 已交付（v0.1.1）

- aarch64 交叉编译通过；qemu-user 下二进制全部 `DT_NEEDED` 解析成功，可解析 `mkxp.json` / `Game.ini` 走到 SDL 初始化
- 端口入口、单游戏启动脚本、RGSS 版本识别、存档落点、RTP 与补丁层搜索约定、端口封面
- aarch64 运行时端口包与源码归档（见 Release 附件）

### 待真机验证

- 无头虚拟机无 GPU，窗口创建需真机 KMSDRM + Panfrost GLES 实测
- Ruby/脚本层在窗口创建之后启动，VM 无法验证，需放真实游戏确认

### 规划中（后续阶段，本版本未实现）

- 双屏下屏面板、PySDL2 封面墙启动器、金手指/调试面板
- 游戏转换器、封面刮削、局域网直传、存档快照回滚

## 三、运行环境与依赖

| 侧 | 要求 |
|---|---|
| 设备 | Anbernic RG DS Plus（RGDS），aarch64，BananaOS 0.8.1，glibc ≥ 2.35 |
| 系统库（由掌机提供，不打包） | SDL2 2.32（双屏补丁版）、SDL2_image 2.0.8、glibc / libm / libgcc_s / libstdc++ / zlib / ALSA |
| 随包私有库（`runtime/lib/`） | physfs、ogg、vorbis、vorbisfile、freetype、pixman、uchardet、libffi、png16、brotlidec、brotlicommon |
| 游戏目录 | 玩家自备 RGSS1 / RGSS2 / RGSS3 游戏文件夹；加密封包 `Game.rgssad/.rgss2a/.rgss3a` 由引擎直接读取 |

## 四、快速开始

### 1. 安装端口包

下载 Release 中的 `PocketRM-aarch64-port.zip`，解压到掌机端口目录，保留顶层 `PocketRM/` 目录：

```
/data/roms/ports/PocketRM/
├── PocketRM.sh                # 端口入口
├── gameinfo.xml
├── port.json
├── data/settings.json
├── images/PocketRM.png
├── patches/
├── scripts/
│   ├── pocketrm-run.sh        # 单游戏启动
│   └── pocketrm-scan.sh       # 扫描可识别游戏
└── runtime/
    ├── mkxp-z                 # 运行时主程序
    └── lib/                   # 随包私有库
```

### 2. 放置游戏

游戏放到以下目录（SD2 优先，缺失时回退 SD1/内置存储）：

```
/run/sd2/roms/rpgss/<分类>/<游戏名>/
/data/roms/rpgss/<分类>/<游戏名>/
```

目录可自由分类，扫描最多向下 4 层。识别规则：

1. 读 `Game.ini` 的 `Library=`：`RGSS1xx` → XP，`RGSS2xx` → VX，`RGSS3xx` → VXAce
2. 无 `Game.ini` 时，存在 `Game.rgss3a` 判为 VXAce；存在 `Game.rgssad` 判为 XP

可选 RTP（运行时包）放到：

```
roms/rpgss/_rtp/XP/
roms/rpgss/_rtp/VX/
roms/rpgss/_rtp/VXAce/
```

### 3. 启动与存档

- 端口菜单选择 PocketRM；入口日志：`PocketRM/logs/pocketrm-last.log`
- 每个游戏的存档落在跟随游戏所在卡的 `roms/savestates/rpgss/<游戏ID>/data/`，不写入游戏目录
- 单游戏运行日志：`roms/savestates/rpgss/<游戏ID>/logs/session.log`

## 五、仓库目录结构

```
PocketRM/
├── README.md / README.zh-CN.md   # 本说明（英 / 中）
├── CHANGELOG.md                  # 版本记录
├── BUILD.md                      # 交叉构建记录（工具链、选项、本地改动、产物清单）
├── THIRD_PARTY_NOTICES.md        # 第三方组件与许可清单
├── LICENSE-PocketRM.md            # 适配层 MIT 许可
│
├── engine/                       # mkxp-z 上游源码快照（git archive 导出）
│   ├── src/  binding/  shader/  assets/  tests/
│   └── subprojects/              # 仅 *.wrap 与 packagefiles 补丁；子项目源码构建期按 wrap 拉取
│
├── porting/                      # BananaOS 适配层（本项目原创脚本与配置）
│   ├── PocketRM.sh               # 端口菜单入口
│   ├── gameinfo.xml              # 端口条目（封面 / 描述）
│   ├── port.json                 # 端口元数据（arch/aarch64、安装目录、封面）
│   ├── data/settings.json        # 启动器默认设置
│   ├── images/PocketRM.png       # 640×480 端口封面
│   ├── patches/README.txt        # 游戏补丁目录说明
│   └── scripts/
│       ├── pocketrm-run.sh        # 单游戏启动：识别版本、生成 mkxp.json、落存档
│       └── pocketrm-scan.sh       # 扫描 rpgss 下可识别的游戏
│
├── build/                        # 交叉构建配置
│   ├── cross-aarch64.txt          # meson 交叉文件（aarch64 主机机、qemu exe_wrapper）
│   ├── env.sh                    # pkg-config / BASERUBY 环境
│   ├── build-config.sh            # meson setup 选项（GLES、内置 Ruby/OpenAL/Theora、禁用 X11/Wayland/Pulse）
│   └── reproduce.sh               # 一键复现构建脚本
│
└── patches/
    ├── 0001-theora-wrap-drop-source-hash.patch
    └── README.md
```

## 六、从源码构建

主机要求：x86_64 Linux（Ubuntu 22.04）交叉编译到 aarch64。完整工具链、sysroot 清单与本地改动见 [BUILD.md](BUILD.md)。

```bash
# 1. 工具链
sudo apt install gcc-aarch64-linux-gnu g++-aarch64-linux-gnu binutils-aarch64-linux-gnu \
                 qemu-aarch64-static meson ninja-build pkg-config cmake ruby

# 2. 准备 aarch64 sysroot（/opt/sysroot-arm64，清单见 BUILD.md）

# 3. 编译
cd build
bash reproduce.sh
# 产物：build-arm64/mkxp-z.aarch64
```

构建选项要点：

- `gfx_backend=gles`、`cjk_fallback_font=true`、ALSA 音频
- 禁用 pulseaudio / pipewire / jack / oss / openssl / X11 / Wayland / libdecor / xkbcommon / dbus / ibus
- `openal_system=disabled`、`theora_system=disabled`（内置静态，规避 libsndio / libcairo 传递依赖）
- `sdl_system=enabled`、`sdl_image_system=enabled`（运行时用掌机补丁版 SDL2，不打包）
- `ruby_system=disabled`（内置 Ruby 3.1.3）

打包：把编译出的 `mkxp-z` 放入 `porting/runtime/`，闭包私有库放入 `porting/runtime/lib/`，按端口包既有目录结构压缩；脚本保持 **LF 行尾**。

## 七、运行时行为

### RGSS 版本识别

优先 `Game.ini` 的 `Library=`（RGSS1xx/2xx/3xx）；其次 `Game.rgss3a` → VXAce、`Game.rgssad` → XP。

### 配置生成

启动脚本在运行目录生成 `mkxp.json`（不改动游戏目录）：

- 存档路径经 `XDG_DATA_HOME` + `dataPathOrg/dataPathApp` 进入 `SDL_GetPrefPath`
- 补丁层目录以 PhysFS 附加路径注入；游戏自带的 `mkxp.json` 作为基底合并，保留其手感设置
- 字体回退：`wqy-microhei` / `wenquanyi micro hei` / `noto sans cjk sc`；`simhei / simsun / ms gothic` 映射到文泉驿

### 运行环境变量（入口与启动脚本设置）

| 变量 | 取值 | 作用 |
|---|---|---|
| `SDL_AUDIODRIVER` | `alsa` | 音频后端 |
| `SDL_OPENGL_ES_DRIVER` | `1` | 强制 GLES 路径 |
| `SDL_KMSDRM_FIRST` | `DSI-2`（可用 `BANANA_TOP` 覆盖） | 选择上屏 CRTC（BananaOS SDL 补丁） |
| `SDL_TOUCH_MOUSE_EVENTS` | `0` | 屏蔽触屏转鼠标事件 |
| `XDG_RUNTIME_DIR` | `/run` | 运行时目录 |
| `LD_LIBRARY_PATH` | `runtime/lib` | 随包私有库搜索路径 |

## 八、配置说明

`porting/data/settings.json` 当前字段：

| 字段 | 取值 | 说明 |
|---|---|---|
| `lang` | `zh_CN` | 界面语言（预留） |
| `renderScale` | `native` | 渲染缩放（预留） |
| `smooth` | `true` | 线性缩放平滑 |
| `fpsCap` | `60` | 帧率上限（预留） |
| `volume` | `80` | 音量（预留） |
| `saveBackups` | `5` | 存档备份份数（预留） |
| `dsQuickBar` | `true` | 下屏快捷栏开关（预留） |
| `defaultRuntime` | `mkxpz` | 默认运行时 |

单游戏 `mkxp.json` 覆写（分辨率、帧率、字体替换、RTP 路径等）属后续阶段；当前由启动脚本生成默认配置。

## 九、排障

| 现象 | 先看什么 |
|---|---|
| 点图标闪退 | `PocketRM/logs/pocketrm-last.log`；入口脚本权限与 LF 行尾；`runtime/mkxp-z` 与 `runtime/lib/` 是否齐全 |
| 黑屏 / `EGL_BAD_*` | `SDL_OPENGL_ES_DRIVER=1` 是否生效；确认真机拿到 Panfrost GLES 上下文；`eglinfo` 查看 EGL 环境 |
| 无声 | `SDL_AUDIODRIVER=alsa`；`/proc/asound/cards`；确认 PulseAudio/PipeWire 未抢占 |
| 启动报缺库 | 对照 `BUILD.md` 的 DT_NEEDED 清单；确认私有库都在 `runtime/lib/`，且未混用掌机同名库 |
| 脚本报错 / 白字 / 卡死 | `<游戏ID>/logs/session.log`；排查缺 RTP、缺字体、调用了 Windows 专属 API（Win32API、字体安装器） |
| 切图被杀 | 1 GB 内存机器上 VXA 大作吃紧；下调引擎图像缓存、开启 zram（后续优化项） |

## 十、路线图

| 阶段 | 交付 | 验收 |
|---|---|---|
| P0 地基 | 交叉编译 mkxp-z aarch64/GLES 二进制；命令行跑通一个 XP 小游戏 | 上屏出标题、能走地图、有声音、A/B 确认取消有效 |
| P1 单屏 MVP | 端口入口 + 单屏启动链 + 存档路径 + 退出清理 | 扫描到多个游戏、可启动/退出、存档落盘、原目录不被改写 |
| P2 双屏 | 下屏触控板 + 快捷栏 + 息屏 | 两进程分别持有不同 CRTC；触控板移光标准确；组合键可停游戏 |
| P3 工具链 | 转换器、封面刮削、局域网直传、升级包 | 单文件封包可转换后直接运行；覆盖升级不丢 data/ |
| P4 增强 | 金手指/调试面板、倍速、快照回滚 | 双屏同显面板；快照可回滚并校验哈希 |

## 十一、许可与第三方

- 引擎 mkxp-z：**GPLv2+**（见 `engine/COPYING`）；本仓库未启用 openssl 选项
- 适配层脚本与配置（`porting/`、`build/`、`patches/`）：**MIT**（见 `LICENSE-PocketRM.md`）
- 各静态/动态链接组件的许可与上游地址见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)
- 本发布不分发游戏本体、存档与日志；玩家自备正版游戏
