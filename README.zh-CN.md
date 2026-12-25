<p align="center"><a href="README.md">English</a> · <strong>简体中文</strong></p>

<h1 align="center">PocketRM</h1>

<p align="center">
  <a href="assets/logo.png"><img src="assets/logo.png" width="240" alt="PocketRM 图标"></a>
</p>

<p align="center">
  <a href="https://github.com/xboo1985/PocketRM/releases"><img src="assets/current-release.svg" alt="当前版本"></a>
  <a href="https://github.com/xboo1985/PocketRM/releases"><img src="assets/github-downloads.svg" alt="GitHub 发布包下载总量"></a>
</p>

<p align="center">面向 Anbernic RG DS / RG DS Plus + BananaOS 的 RPG Maker XP / VX / VX Ace 运行时——把游戏放进 <code>roms/rpgss/</code>，主菜单原生货架直接列出、选中即玩，按键对齐 EasyRPG。</p>

> **非官方声明。** PocketRM 是一款面向 BananaOS 的非官方应用，并非由 BananaOS 开发者制作、认可或支持，也不与其存在任何关联。支持与问题反馈请提交到本项目自己的 [issue 追踪器](https://github.com/xboo1985/PocketRM/issues)，而非 BananaOS 项目。

<p align="center"><a href="https://github.com/xboo1985/PocketRM/releases/tag/v0.2.10"><strong>v0.2.10 · 正式版</strong></a> · BananaOS 0.8.1</p>

<p align="center">
  <a href="https://github.com/xboo1985/PocketRM/releases/download/v0.2.10/PocketRM-v0.2.10-BananaOS-aarch64.zip"><strong>下载 ZIP · AArch64 · 11.2 MiB</strong></a> · <a href="#在-bananaos-上安装">安装</a> · <a href="THIRD_PARTY_NOTICES.md">来源与致谢</a>
</p>

## 这是什么

PocketRM 把 **RPG Maker XP / VX / VX Ace** 游戏放到掌机卡里，由 BananaOS 原生货架直接列出、选中即运行。引擎基于 [mkxp-z](https://github.com/mkxp-z/mkxp-z) 2.4.2（C++ / MRI Ruby 3.1.3，OpenGL ES 渲染，ALSA 音频），围绕这台仅 KMSDRM 的掌机做了裁剪适配。应用采用与同作者项目 [easyrpg-banana](https://github.com/xboo1985/easyrpg-banana) 相同的商店应用形态：装在 `/data/store/apps/pocketrm/`，通过 `systems.conf` 的 `[rpgss]` 段注册成原生系统，不走 Ports 菜单。

- **原生系统货架** —— `roms/rpgss/` 下的每个游戏文件夹或 `.zip` 都会出现在主菜单「RPG Maker」行，选中即直接启动。文件夹游戏不用改名、不用压缩：`auto-cover.py` 会自动生成 `<名字>.rgssdir` 占位文件，让货架把文件夹列出来。
- **标题画面自动封面（v0.2.7）** —— 缺封面的游戏从自己的标题画面提取：`auto-cover.py` 读取 `Data/System.rvdata2`（XP 为 `System.rxdata` / `System.rvdata`）里的 `@title1_name` / `@title_name`，在散装文件或 `Game.rgss3a` / `Game.rgss2a` / `Game.rgssad` 加密档案里定位 `Graphics/Titles1`（VX / VX Ace）或 `Graphics/Titles`（XP）的标题图，等比缩放成货架要求的 320×448 `media/box/<stem>.png`。有 `Titles2` 前景图时按同一比例叠在中央；XP 自定义标题画面（`Graphics/Pictures/Title-BG*.png`）作为兜底。不再生成文字占位卡，找不到标题图的游戏就不生成封面。
- **按键对齐 EasyRPG 与强制退出（v0.2.4 / v0.2.5）** —— `launch-game.sh` 导出 `SDL_GAMECONTROLLERCONFIG`，键帽与同机 EasyRPG 一致：**A** 确定、**B** 取消/菜单、**Y** 冲刺（Shift）、**X** 附加键、**L/R** 翻页、十字键方向。游戏运行中按 **F + Start**，经系统 `/usr/libexec/banana/gw-hotkeys` 发送 SIGTERM 强制退出并回到货架。
- **zip 缓存与存档落点** —— `.zip` 游戏解包到可写缓存（`roms/rpgss/.pocketrm-cache/<md5>/`），不写入游戏原目录。存档落在游戏所在卡的 `roms/savestates/rpgss/<游戏ID>/data/`；每局会写 `logs/launcher.log`（路径、RGSS 版本、生效配置、退出码、时长）和 `logs/session.log`（引擎输出，上一份保留为 `session.prev.log`）。
- **Win32API 兜底（v0.2.10）** —— RPG Maker 时代的游戏常用 `Win32API.new('kernel32' / 'user32', ...)` 做音量、假全屏、窗口技巧。mkxp-z 的 MiniFFI 在 DLL 不存在时直接抛 `RuntimeError`，而这发生在脚本加载阶段，游戏还没到标题画面就退出。`patches/000-win32-stub.rb` 现在通过 `mkxp.json` 的 `preloadScript` 先执行，把加载不到的库变成返回 0 的空操作；能加载的库仍走原实现。
- **脚本兼容修复（v0.2.6）** —— 游戏同时带 `Game.rgss3a` 和散装 `Data/Scripts.rvdata2` 时，把游戏目录放到 `mkxp.json` 的 `patches` 最前面，让散装兼容脚本覆盖档案里的旧副本；游戏自带 `mkxp.json` 作为基底合并。
- **内置运行时** —— 静态编译 Ruby 3.1.3p185、OpenAL-soft、SDL2_sound、theoraplay，加 `runtime/lib/` 里 11 个私有 SONAME 库；图形复用掌机系统 SDL2（双屏补丁版）与 SDL2_image，音频走 ALSA。
- **系统货架图标 + 幂等安装/卸载** —— `install.sh` 逐字节保留地把 `[rpgss]` 合并进 `systems.conf`，用 `shelf-icon.py` 把 `icons.rpgss` 写入当前主题 json，并在两卡创建 RTP 目录。`uninstall.sh` 反向还原注册并移除应用，游戏、存档与封面全部保留。
- **安装无需编译器** —— 辅助脚本全部是纯 Python 3 + ctypes，无 pip 依赖。

### 设备支持

- **Anbernic RG DS Plus** —— 在 BananaOS 0.8.1 上完成真机验证（货架启动、zip 版 VX Ace 游戏、文件夹版 XP 游戏、封面、F + Start 强制退出）。
- **Anbernic RG DS** —— 同一份 aarch64 商店包与相同安装流程；未在真机单独验证，欢迎有设备的用户反馈。

## 在 BananaOS 上安装

在 **RG DS / RG DS Plus**（BananaOS 0.8.1）上：

1. 下载 [v0.2.10 ZIP](https://github.com/xboo1985/PocketRM/releases/download/v0.2.10/PocketRM-v0.2.10-BananaOS-aarch64.zip)；
2. 解压到第一张卡的 **`/data/store` 目录**。ZIP 顶层直接是 `apps/` 和 `tiles/`，没有 `store/` 外层，也没有 `roms/ports/`；
3. 打开 **PocketRM** 磁贴一次，`launch.sh` 会自动完成注册；也可手动运行 `sh /data/store/apps/pocketrm/install.sh`；
4. 把你自己的 RPG Maker XP / VX / VX Ace 游戏**文件夹**（含 `Game.ini` / `Game.rgss3a` / `Game.rgss2a` / `Game.rgssad`）或 `.zip` 包放到任意一张卡的 `roms/rpgss/`。ZIP 不含任何商业游戏。

游戏版本按 `Game.ini` 的 `Library=` 识别（`RGSS1xx` → XP，`RGSS2xx` → VX，`RGSS3xx` → VX Ace）；没有 `Game.ini` 时按 `Game.rgss3a` / `Game.rgss2a` / `Game.rgssad` 判断。可选 RTP 放到 `roms/rpgss/_rtp/{XP,VX,VXAce}/`。

## 按键说明

| 按键 | 游戏内功能 |
|---|---|
| A | 确定 |
| B | 取消 / 打开菜单 |
| Y | 冲刺（Shift） |
| X | 附加键（X 键） |
| L / R | 上一页 / 下一页 |
| 十字键 | 方向 |
| **F + Start** | 强制退出并回到货架 |

## 说明

- **封面** —— 后台扫描不会覆盖已有的 `media/box/<stem>.png`。想用当前的标题画面提取逻辑重新生成，执行 `python3 /data/store/apps/pocketrm/bin/auto-cover.py --force`（加 `--dry-run` 只列出待处理的游戏）。游戏需要可读的 `System` 数据文件和 `Graphics/Titles*` 下的标题图，否则不生成封面。
- **卸载** —— `sh /data/store/apps/pocketrm/uninstall.sh` 会还原 `systems.conf`、`settings.conf` 与主题图标映射，再删除磁贴与应用文件；`roms/rpgss/` 里的游戏、存档、缓存与封面保留。日志在 `/data/roms/rpgss/.pocketrm-cache/`。
- **性能** —— `[rpgss]` 系统段使用 `perf = balanced`。VX Ace 重型标题画面在 1 GB 内存下较紧张。
- **v0.2 暂不含** 应用内双屏选择器、设置面板与 7z/squashfs 支持；游戏画面走上屏，压缩包只支持 `.zip`。
- **构建记录** —— 工具链、meson 选项、本地补丁与运行时 DT_NEEDED 清单见 [BUILD.md](BUILD.md)；引擎版本与运行时哈希见 Release 说明和下表。

### 固定运行时

| 项目 | 值 |
|---|---|
| 引擎 | mkxp-z 2.4.2（提交 `a8f9d9ee`，GLES 后端） |
| 内置 Ruby | 3.1.3p185 |
| 运行时主程序 | `runtime/mkxp-z`，19,411,640 字节 |
| 运行时 SHA256 | `7ac59ff38778d3da3fcd01a2c6703c438dbb700f06b7dee39dbe4f43f5ae964c` |
| 私有库 | `runtime/lib/` 下 11 个 SONAME `.so`（physfs、ogg、vorbis、vorbisfile、freetype、pixman、uchardet、libffi、png16、brotlidec、brotlicommon） |
| 系统库（由掌机提供） | SDL2 2.32（双屏补丁版）、SDL2_image 2.0.8、glibc / libm / libgcc_s / libstdc++ / zlib / ALSA |

## 仓库目录结构

```
PocketRM/
├── README.md / README.zh-CN.md   # 本说明（英 / 中）
├── CHANGELOG.md                  # 版本记录
├── BUILD.md                      # 交叉构建记录
├── THIRD_PARTY_NOTICES.md        # 第三方组件与许可清单
├── LICENSE-PocketRM.md           # 适配层 MIT 许可
├── assets/                       # 图标与 README 徽章
├── packaging/                    # v0.2 商店应用打包层
│   ├── build-package.sh          # 组装 apps/ + tiles/、zip、生成 SHA256SUMS
│   ├── install-package.sh        # ZIP 根目录的手动安装脚本
│   ├── app/
│   │   ├── launch.sh / launch-game.sh / install.sh / uninstall.sh
│   │   ├── bin/merge-systems.py  # [rpgss] 段安全合并 / 移除
│   │   ├── bin/auto-cover.py     # 缺封面游戏从包内标题画面生成封面
│   │   ├── bin/shelf-icon.py     # 主题图标映射安装 / 还原
│   │   ├── bin/unpack-game.py    # zip 嵌套目录定位与平铺解包
│   │   └── patches/              # 全局 Ruby 补丁
│   └── tiles/PocketRM.sh         # 商店磁贴包装脚本
├── engine/                       # mkxp-z 上游源码快照（git archive）
├── porting/                      # v0.1.1 Ports 形态（历史参考）
├── build/                        # 交叉构建配置
└── patches/                      # 上游源码补丁
```

## 构建 / 打包

主机：x86_64 Linux 交叉编译到 aarch64；完整工具链与本地改动见 [BUILD.md](BUILD.md)。

```bash
# 1. 工具链与 sysroot 见 BUILD.md
cd build && bash reproduce.sh          # 产物：build-arm64/mkxp-z.aarch64

# 2. 用编译好的运行时打包
POCKETRM_RUNTIME_DIR=/path/to/runtime sh packaging/build-package.sh
# 或复用 v0.1.1 风格 port ZIP 里的 runtime/：
POCKETRM_RUNTIME_ZIP=/path/to/PocketRM-aarch64-port.zip sh packaging/build-package.sh
# 产物：dist/PocketRM-v<VER>-BananaOS-aarch64.zip
```

脚本统一使用 **LF 行尾**（由 `.gitattributes` 约束）。

## 来源与致谢

PocketRM 适配层（`packaging/`、`build/`、`patches/`）采用 **MIT** 许可（见 [LICENSE-PocketRM.md](LICENSE-PocketRM.md)）。引擎为 [mkxp-z](https://github.com/mkxp-z/mkxp-z)，**GPLv2+**（`engine/COPYING`）；随包组件及上游地址见 [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)。本仓库只包含运行时、脚本与构建配置，不含任何游戏本体、存档或日志。