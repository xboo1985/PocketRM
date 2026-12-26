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

<p align="center"><a href="https://github.com/xboo1985/PocketRM/releases/tag/v0.2.11"><strong>v0.2.11 · 正式版</strong></a> · BananaOS 0.8.1</p>

<p align="center">
  <a href="https://github.com/xboo1985/PocketRM/releases/download/v0.2.11/PocketRM-v0.2.11-BananaOS-aarch64.zip"><strong>下载 ZIP · AArch64 · 11.2 MiB</strong></a> · <a href="#在-bananaos-上安装">安装</a> · <a href="#rtp-资源包可选">RTP 资源包</a> · <a href="THIRD_PARTY_NOTICES.md">来源与致谢</a>
</p>

## 这是什么

PocketRM 把 **RPG Maker XP / VX / VX Ace** 游戏放到掌机卡里，由 BananaOS 原生货架直接列出、选中即运行。引擎基于 [mkxp-z](https://github.com/mkxp-z/mkxp-z) 2.4.2（C++ / MRI Ruby 3.1.3，OpenGL ES 渲染，ALSA 音频），围绕这台仅 KMSDRM 的掌机做了裁剪适配。应用采用与同作者项目 [easyrpg-banana](https://github.com/xboo1985/easyrpg-banana) 相同的商店应用形态：装在 `/data/store/apps/pocketrm/`，通过 `systems.conf` 的 `[rpgss]` 段注册成原生系统，不走 Ports 菜单。

- **原生系统货架** —— `roms/rpgss/` 下的每个游戏文件夹或 `.zip` 都会出现在主菜单「RPG Maker」行，选中即直接启动。文件夹游戏不用改名、不用压缩：`auto-cover.py` 会自动生成 `<名字>.rgssdir` 占位文件，让货架把文件夹列出来。
- **标题画面自动封面（v0.2.7）** —— 缺封面的游戏从自己的标题画面提取：`auto-cover.py` 读取 `Data/System.rvdata2`（XP 为 `System.rxdata` / `System.rvdata`）里的 `@title1_name` / `@title_name`，在散装文件或 `Game.rgss3a` / `Game.rgss2a` / `Game.rgssad` 加密档案里定位 `Graphics/Titles1`（VX / VX Ace）或 `Graphics/Titles`（XP）的标题图，等比缩放成货架要求的 320×448 `media/box/<stem>.png`。有 `Titles2` 前景图时按同一比例叠在中央；XP 自定义标题画面（`Graphics/Pictures/Title-BG*.png`）作为兜底。不再生成文字占位卡，找不到标题图的游戏就不生成封面。
- **按键对齐 EasyRPG 与强制退出（v0.2.4 / v0.2.5）** —— `launch-game.sh` 导出 `SDL_GAMECONTROLLERCONFIG`，键帽与同机 EasyRPG 一致：**A** 确定、**B** 取消/菜单、**Y** 冲刺（Shift）、**X** 附加键、**L/R** 翻页、十字键方向。游戏运行中按 **F + Start**，经系统 `/usr/libexec/banana/gw-hotkeys` 发送 SIGTERM 强制退出并回到货架。
- **zip 缓存与存档落点** —— `.zip` 游戏解包到可写缓存（`roms/rpgss/.pocketrm-cache/<md5>/`），不写入游戏原目录。存档落在游戏所在卡的 `roms/savestates/rpgss/<游戏ID>/data/`；每局会写 `logs/launcher.log`（路径、RGSS 版本、生效配置、退出码、时长）和 `logs/session.log`（引擎输出，上一份保留为 `session.prev.log`）。
- **Win32API 兜底（v0.2.10）** —— RPG Maker 时代的游戏常用 `Win32API.new('kernel32' / 'user32', ...)` 做音量、假全屏、窗口技巧。mkxp-z 的 MiniFFI 在 DLL 不存在时直接抛 `RuntimeError`，而这发生在脚本加载阶段，游戏还没到标题画面就退出。`patches/000-win32-stub.rb` 现在通过 `mkxp.json` 的 `preloadScript` 先执行，把加载不到的库变成返回 0 的空操作；能加载的库仍走原实现。
- **Ruby 1.8 属性名兼容（v0.2.11）** —— 老 RGSS 脚本会写 `attr_accessor :$book1`：Ruby 1.8 不报错，Ruby 3.1 在脚本加载阶段抛 `NameError: invalid attribute name '$book1'`。`patches/001-ruby18-attrs.rb`（同样走 `preloadScript`）把 `$` 开头的名字从 `attr_accessor` / `attr_reader` / `attr_writer` 里过滤掉，其余照常定义；修复 2005 年的 RMXP 作品《黑暗圣剑传说》（`blackan`，`002:Game_Temp:58`）。
- **RTP 不进主包、改为单独资源包（v0.2.11）** —— 三套官方 RTP 合计约 250 MB，**不**打进应用 ZIP（主包仍是 11.2 MiB）。请到 Release 附件自行下载 `PocketRM-RTP-XP.zip` / `PocketRM-RTP-VX.zip` / `PocketRM-RTP-VXAce.zip`，解压到 `roms/rpgss/_rtp/{XP,VX,VXAce}/`；也可以把 ZIP 放到 `roms/rpgss/`，`launch-game.sh` 首次启动时会替你自动展开。详见 [RTP 资源包](#rtp-资源包可选)。
- **双卡 RTP 搜索（v0.2.11）** —— 两张卡上找到的 `_rtp`（`/run/sd2/roms/rpgss/_rtp`、`/data/roms/rpgss/_rtp`）都会进入 `mkxp.json` 的 `RTP` 数组，并写一行 `RTP: …` 进 `launcher.log`；旧版见到第一张卡的 `_rtp` 就停下，另一张卡上的 RTP 用不上。
- **脚本兼容修复（v0.2.6）** —— 游戏同时带 `Game.rgss3a` 和散装 `Data/Scripts.rvdata2` 时，把游戏目录放到 `mkxp.json` 的 `patches` 最前面，让散装兼容脚本覆盖档案里的旧副本；游戏自带 `mkxp.json` 作为基底合并。
- **内置运行时** —— 静态编译 Ruby 3.1.3p185、OpenAL-soft、SDL2_sound、theoraplay，加 `runtime/lib/` 里 11 个私有 SONAME 库；图形复用掌机系统 SDL2（双屏补丁版）与 SDL2_image，音频走 ALSA。
- **双屏游戏墙（v0.3.0）** —— 从商店打开 PocketRM 磁贴不再只是「注册完就退」，而是进启动器：
  **上屏** 4 列 × 2 行封面墙（一屏 8 个，方向键移动、X 按卡筛选、Y 进设置），**下屏**是选中游戏的
  详情页（引擎版本、卡位、体积、路径、简介、存档数与最近存档时间、RTP 就位状态、
  封面・缓存・字体三项体检、底部按键条）。它不碰 DRM，只把两帧 640×480 RGBA8888 写进系统现成的
  双屏桥接（`/dev/shm/easyrpg-app-top|bottom`）；启动游戏前先停桥接交出 DRM master，退出后自动重开
  ——这也是游戏运行时下屏保持黑屏的原因。货架图标仍然直启游戏，启动器是纯增量。
- **系统货架图标 + 幂等安装/卸载** —— `install.sh` 逐字节保留地把 `[rpgss]` 合并进 `systems.conf`，用 `shelf-icon.py` 把 `icons.rpgss` 写入当前主题 json，并在两卡创建 RTP 目录。`uninstall.sh` 反向还原注册并移除应用，游戏、存档与封面全部保留。
- **安装无需编译器** —— 辅助脚本全部是纯 Python 3 + ctypes，无 pip 依赖。

### 设备支持

- **Anbernic RG DS Plus** —— 在 BananaOS 0.8.1 上完成真机验证（货架启动、zip 版 VX Ace 游戏、文件夹版 XP 游戏、封面、F + Start 强制退出）。
- **Anbernic RG DS** —— 同一份 aarch64 商店包与相同安装流程；未在真机单独验证，欢迎有设备的用户反馈。

## 在 BananaOS 上安装

在 **RG DS / RG DS Plus**（BananaOS 0.8.1）上：

1. 下载 [v0.2.11 ZIP](https://github.com/xboo1985/PocketRM/releases/download/v0.2.11/PocketRM-v0.2.11-BananaOS-aarch64.zip)；
2. 解压到第一张卡的 **`/data/store` 目录**。ZIP 顶层直接是 `apps/` 和 `tiles/`，没有 `store/` 外层，也没有 `roms/ports/`；
3. 打开 **PocketRM** 磁贴一次，`launch.sh` 会自动完成注册；也可手动运行 `sh /data/store/apps/pocketrm/install.sh`；
4. 把你自己的 RPG Maker XP / VX / VX Ace 游戏**文件夹**（含 `Game.ini` / `Game.rgss3a` / `Game.rgss2a` / `Game.rgssad`）或 `.zip` 包放到任意一张卡的 `roms/rpgss/`。ZIP 不含任何商业游戏；
5. 游戏需要 RTP 素材时，RTP 资源包要**自行下载并解压**，见 [RTP 资源包](#rtp-资源包可选)。

游戏版本按 `Game.ini` 的 `Library=` 识别（`RGSS1xx` → XP，`RGSS2xx` → VX，`RGSS3xx` → VX Ace）；没有 `Game.ini` 时按 `Game.rgss3a` / `Game.rgss2a` / `Game.rgssad` 判断。RTP 素材放到任意一张卡（SD2 或 `/data`）的 `roms/rpgss/_rtp/{XP,VX,VXAce}/`；**RTP 不在应用安装包里**。

## RTP 资源包（可选）

RPG Maker 官方运行库体积很大（XP 20 MB、VX 39 MB、VX Ace 193 MB，合计约 250 MB，几乎全是 PNG/OGG，再压缩也小不了多少），所以 PocketRM **不把它打进应用包**。需要 RTP 的玩家请**自行下载对应资源包并解压**——缺少 RTP 素材的游戏会在启动时报 `No such file or directory - Graphics/Titles1/Fountain`（举例）然后秒退。

Release 附件（KADOKAWA/Enterbrain 官方 RTP 原样重新打包）：

| 附件 | 引擎 | 解压后体积 | 解压到 |
|---|---|---|---|
| `PocketRM-RTP-XP.zip` | RPG Maker XP（RGSS1） | 20.3 MB | `roms/rpgss/_rtp/XP/` |
| `PocketRM-RTP-VX.zip` | RPG Maker VX（RGSS2） | 39.0 MB | `roms/rpgss/_rtp/VX/` |
| `PocketRM-RTP-VXAce.zip` | RPG Maker VX Ace（RGSS3） | 193.2 MB | `roms/rpgss/_rtp/VXAce/` |

选你要放的那张卡（SD2 或内置 `/data`），解压到 `roms/rpgss/_rtp/` 下，最终目录结构应为：

```
<卡>/roms/rpgss/_rtp/
├── XP/     {Graphics, Audio}
├── VX/     {Graphics, Audio, Fonts}
└── VXAce/  {Graphics, Audio, Fonts}
```

快速检查：`_rtp/VXAce/Graphics/Titles1/Fountain.png` 存在即 VX Ace 已就位。两张卡都会搜索（v0.2.11）。

省事做法：也可以不手动解压，直接把 `PocketRM-RTP-XP.zip` / `-VX.zip` / `-VXAce.zip` 放到 `<卡>/roms/rpgss/` 下，`launch-game.sh` 会在下次启动游戏时自动展开到 `<卡>/roms/rpgss/_rtp/<ENG>/`，并用 `<卡>/roms/rpgss/_rtp/.<ENG>.zip-stamp` 记住源 ZIP，不会重复解压。ZIP 文件名必须完全一致。

也可以直接从官方下载：`https://dl.komodo.jp/rpgmakerweb/run-time-packages/` 下的 `xp_rtp104e.exe`、`vx_rtp102e.zip`、`RPGVXAce_RTP.zip`（前两个是 Inno Setup 安装包，需要用 `innoextract` 解；解出来的目录放到 `_rtp/` 下时文件夹名必须是 `XP` / `VX` / `VXAce`）。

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
| 运行时主程序 | `runtime/mkxp-z`，19,423,928 字节 |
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