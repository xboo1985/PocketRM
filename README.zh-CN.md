# PocketRM

**RPG Maker XP / VX / VX Ace 运行时，面向 Anbernic RG DS Plus（RGDS，aarch64 / BananaOS 0.8.1）。**

![PocketRM](porting/images/PocketRM.png)

| 项 | 内容 |
|---|---|
| 版本 | **0.2.7（已在 RG DS Plus / BananaOS 0.8.1 实机验证）** |
| 引擎 | 上游 [mkxp-z](https://github.com/mkxp-z/mkxp-z) 2.4.2（commit `a8f9d9ee`，OpenGL ES 后端） |
| 内置运行时 | Ruby 3.1.3p185；OpenAL-soft、SDL2_sound、theoraplay 内置静态编译 |
| 目标机型 | RG DS Plus，1024×768 双屏，仅 KMSDRM（无 X11/Wayland），ALSA 音频 |
| 形态 | BananaOS 原生系统货架：游戏放进 `roms/rpgss/`，出现在主菜单「RPG Maker」行，选中即运行 |

> 本仓库只包含运行时、适配脚本与构建配置，**不含任何游戏本体、存档或日志**。请自备正版游戏。

英文说明见 [README.md](README.md) · 版本记录见 [CHANGELOG.md](CHANGELOG.md) · 构建记录见 [BUILD.md](BUILD.md) · v0.2 设计方案见 [docs/DESIGN-v0.2-shelf.md](docs/DESIGN-v0.2-shelf.md)

---

## 一、简介

PocketRM 把 RPG Maker **XP / VX / VX Ace** 的游戏放到掌机卡里，由 BananaOS 原生货架直接列出、
选中即运行。引擎基于 mkxp-z（C++ / MRI Ruby，GLES 渲染），本仓库围绕这台无 X11/Wayland 的
KMSDRM 掌机做了裁剪适配：

- 图形：OpenGL ES（`SDL_OPENGL_ES_DRIVER=1`，Panfrost GLES）
- 音频：ALSA；禁用 PulseAudio / PipeWire / JACK / OSS
- 依赖：OpenAL、theoraplay 改为内置静态，避免拉入 `libsndio` / `libcairo` 等掌机上缺失的传递依赖
- 运行时复用掌机系统 SDL2（双屏补丁版）与 SDL2_image，不随包打包

v0.2 参考同作者 [easyrpg-banana](https://github.com/xboo1985/easyrpg-banana) 的商店应用形态：
应用装在 `/data/store/apps/pocketrm/`，通过 `systems.conf` 的 `[rpgss]` 段注册成一个原生系统，
不再走 Ports 菜单。

## 二、功能现状

### v0.2.7 已实机验证

- 商店应用布局：`apps/pocketrm/` + `tiles/` 磁贴，解压到 `/data/store` 即可
- 系统段注册：`[rpgss]` 段安全合并到 `systems.conf`，段外内容逐字节保留；卸载反向清理
- 货架启动链路：`launch-game.sh %ROM%` 接收游戏路径，zip 解包到可写缓存，识别版本、生成 `mkxp.json`、落存档
- 文件夹游戏：`auto-cover.py` 生成 `<名字>.rgssdir` 占位文件上货架；F + Start 强制退出（`gw-hotkeys`）
- 按键对齐 EasyRPG：A 确定、B 取消/菜单、Y 冲刺（Shift）、X 附加键、L/R 翻页、十字键方向
- 自动封面：后台为缺封面游戏从游戏包解出标题画面（`Graphics/Titles*`，散装文件或 `Game.rgss3a/.rgss2a/.rgssad` 加密档案内均可）缩放成 320×448，不再画文字占位卡
- 主题图标映射、幂等安装/卸载、两卡 RTP 目录与说明
- 辅助脚本：系统段合并、zip 嵌套解包、主题图标、标题画面封面生成（纯 Python + ctypes，无第三方依赖）

### 已知限制

- 应用内双屏选择器与设置界面尚未实现，游戏画面走上屏
- 仅支持 `.zip` 打包，不支持 7z / squashfs
- VX Ace 重型标题画面在 1 GB 内存下较紧张

## 三、运行环境与依赖

| 侧 | 要求 |
|---|---|
| 设备 | Anbernic RG DS Plus（RGDS），aarch64，BananaOS 0.8.1，glibc ≥ 2.35 |
| 系统库（由掌机提供，不打包） | SDL2 2.32（双屏补丁版）、SDL2_image 2.0.8、glibc / libm / libgcc_s / libstdc++ / zlib / ALSA |
| 随包私有库（`runtime/lib/`） | physfs、ogg、vorbis、vorbisfile、freetype、pixman、uchardet、libffi、png16、brotlidec、brotlicommon |
| 游戏数据 | 玩家自备 RGSS1 / RGSS2 / RGSS3 游戏文件夹；加密封包 `Game.rgssad/.rgss2a/.rgss3a` 由引擎直接读取；`.zip` 打包游戏可解包运行 |

## 四、快速开始

### 1. 安装

把 v0.2 商店包解压到 `/data/store`（包根直接是 `apps/` 与 `tiles/`，无 `store/` 外层）：

```
/data/store/
├── apps/pocketrm/
│   ├── launch.sh            商店磁贴入口（补注册、补封面）
│   ├── launch-game.sh       货架入口：接收 %ROM%，解包缓存、识别版本、启动引擎
│   ├── install.sh           幂等注册系统段与主题图标
│   ├── uninstall.sh         完整卸载（保留游戏/存档）
│   ├── bin/                 系统段合并、自动封面、主题图标、zip 解包
│   ├── runtime/mkxp-z       运行时主程序 + lib/ 私有库
│   ├── patches/             全局 Ruby 补丁（可选）
│   └── assets/icon.png
└── tiles/PocketRM.sh        商店磁贴包装脚本 + media/box|label 封面
```

手工安装：`sh /data/store/install.sh`（商店按 catalog 契约安装时不用它）。
首次进入后 `install.sh` 会在 `systems.conf` 注册 `[rpgss]` 系统。

### 2. 放置游戏

游戏放到以下目录（卡2 优先，缺失时回退内置存储）：

```
/run/sd2/roms/rpgss/<游戏名>/
/data/roms/rpgss/<游戏名>/
```

也支持 `.zip` 打包游戏（放到同一目录即可）。识别规则：

1. 读 `Game.ini` 的 `Library=`：`RGSS1xx` → XP，`RGSS2xx` → VX，`RGSS3xx` → VXAce
2. 无 `Game.ini` 时，存在 `Game.rgss3a` 判为 VXAce；`Game.rgss2a` → VX；`Game.rgssad` → XP

可选 RTP（运行时包）放到：

```
roms/rpgss/_rtp/XP/
roms/rpgss/_rtp/VX/
roms/rpgss/_rtp/VXAce/
```

### 3. 启动与存档

- 主菜单「RPG Maker」货架里选中游戏即运行；商店磁贴 PocketRM 用于补注册与补封面
- 每个游戏的存档落在跟随游戏所在卡的 `roms/savestates/rpgss/<游戏ID>/data/`，不写入游戏目录
- 单游戏运行日志：`roms/savestates/rpgss/<游戏ID>/logs/session.log`
- 崩溃状态提示：`/data/roms/rpgss/.pocketrm-exit.status`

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
│
├── packaging/                    # v0.2 商店应用打包层（本项目原创脚本与配置）
│   ├── build-package.sh          # 组装 apps/ + tiles/ 并打 ZIP、生成 SHA256SUMS
│   ├── install-package.sh        # 包根手动安装便利脚本
│   ├── app/
│   │   ├── launch.sh / launch-game.sh / install.sh / uninstall.sh
│   │   ├── bin/merge-systems.py  # [rpgss] 段安全合并 / 移除
│   │   ├── bin/auto-cover.py     # 缺封面游戏从包内标题画面生成货架封面
│   │   ├── bin/shelf-icon.py     # 主题图标映射安装 / 还原
│   │   ├── bin/unpack-game.py    # zip 嵌套目录定位与平铺解包
│   │   └── patches/              # 全局 Ruby 补丁
│   └── tiles/PocketRM.sh         # 商店磁贴包装脚本
│
├── porting/                      # v0.1.1 Ports 形态（历史参考，v0.2 不再随包发布）
├── build/                        # 交叉构建配置
└── patches/                      # 上游源码补丁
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

打包（把编译出的运行时交给 build 脚本）：

```bash
# 方式一：指定含 mkxp-z 与 lib/ 的运行时目录
POCKETRM_RUNTIME_DIR=/path/to/runtime sh packaging/build-package.sh
# 方式二：从 v0.1.1 风格端口包 ZIP 抽取 runtime/
POCKETRM_RUNTIME_ZIP=/path/to/PocketRM-aarch64-port.zip sh packaging/build-package.sh
# 产物：dist/PocketRM-v<VER>-BananaOS-aarch64.zip
```

脚本统一 **LF 行尾**（仓库 `.gitattributes` 强制）。

## 七、运行时行为

### RGSS 版本识别

优先 `Game.ini` 的 `Library=`（RGSS1xx/2xx/3xx）；其次 `Game.rgss3a` → VXAce、`Game.rgss2a` → VX、`Game.rgssad` → XP。

### 配置生成

启动脚本在运行目录生成 `mkxp.json`（不改动游戏目录）：

- 存档路径经 `XDG_DATA_HOME` + `dataPathOrg/dataPathApp` 进入 `SDL_GetPrefPath`
- 补丁层目录以 PhysFS 附加路径注入；游戏自带的 `mkxp.json` 作为基底合并，保留其手感设置
- 字体回退：`wqy-microhei` / `wenquanyi micro hei` / `noto sans cjk sc`；`simhei / simsun / ms gothic` 映射到文泉驿

### 运行环境变量

| 变量 | 取值 | 作用 |
|---|---|---|
| `SDL_AUDIODRIVER` | `alsa` | 音频后端 |
| `SDL_OPENGL_ES_DRIVER` | `1` | 强制 GLES 路径 |
| `SDL_KMSDRM_FIRST` | `DSI-2`（可用 `BANANA_TOP` 覆盖） | 选择上屏 CRTC（BananaOS SDL 补丁） |
| `SDL_TOUCH_MOUSE_EVENTS` | `0` | 屏蔽触屏转鼠标事件 |
| `XDG_RUNTIME_DIR` | `/run` | 运行时目录 |
| `LD_LIBRARY_PATH` | `runtime/lib` | 随包私有库搜索路径 |

## 八、排障

| 现象 | 先看什么 |
|---|---|
| 点游戏闪退 | `<游戏ID>/logs/session.log`；脚本权限与 LF 行尾；`runtime/mkxp-z` 与 `runtime/lib/` 是否齐全 |
| 货架里看不到游戏 | 游戏是否在 `roms/rpgss/` 下；`systems.conf` 是否有 `[rpgss]` 段；`/run/banana/systems.conf` 合并结果 |
| 黑屏 / `EGL_BAD_*` | `SDL_OPENGL_ES_DRIVER=1` 是否生效；确认真机拿到 Panfrost GLES 上下文；`eglinfo` 查看 EGL 环境 |
| 无声 | `SDL_AUDIODRIVER=alsa`；`/proc/asound/cards`；确认 PulseAudio/PipeWire 未抢占 |
| 启动报缺库 | 对照 `BUILD.md` 的 DT_NEEDED 清单；确认私有库都在 `runtime/lib/`，且未混用掌机同名库 |
| 脚本报错 / 白字 / 卡死 | `<游戏ID>/logs/session.log`；排查缺 RTP、缺字体、调用了 Windows 专属 API（Win32API、字体安装器） |
| 切图被杀 | 1 GB 内存机器上 VXA 大作吃紧；下调引擎图像缓存、开启 zram（后续优化项） |

## 九、路线图

| 阶段 | 交付 | 验收 |
|---|---|---|
| P0 地基 | 交叉编译 mkxp-z aarch64/GLES 二进制；命令行跑通一个 XP 小游戏 | 上屏出标题、能走地图、有声音、A/B 确认取消有效 |
| P1 货架 MVP | 商店应用 + 系统段注册 + 货架直出链路 + 存档路径 + 退出清理 | 多个游戏在货架列出、可启动/退出、存档落盘、原目录不被改写 |
| P2 双屏 | 下屏触控板 + 快捷栏 + 息屏；应用内选择器 | 两进程分别持有不同 CRTC；触控板移光标准确；组合键可停游戏 |
| P3 工具链 | 转换器、封面刮削、局域网直传、升级包 | 单文件封包可转换后直接运行；覆盖升级不丢 data/ |
| P4 增强 | 金手指/调试面板、倍速、快照回滚 | 双屏同显面板；快照可回滚并校验哈希 |

## 十、许可与第三方

- 引擎 mkxp-z：**GPLv2+**（见 `engine/COPYING`）；本仓库未启用 openssl 选项
- 适配层脚本与配置（`packaging/`、`build/`、`patches/`）：**MIT**（见 `LICENSE-PocketRM.md`）
- 各静态/动态链接组件的许可与上游地址见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)
- 本发布不分发游戏本体、存档与日志；玩家自备正版游戏
