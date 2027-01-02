<p align="center"><a href="README.md">English</a> · <strong>简体中文</strong></p>

<h1 align="center">PocketRM</h1>

<p align="center">
  <a href="assets/logo.png"><img src="assets/logo.png" width="240" alt="PocketRM 图标"></a>
</p>

<p align="center">
  <a href="https://github.com/xboo1985/PocketRM/releases"><img src="assets/current-release.svg" alt="当前版本"></a>
  <a href="https://github.com/xboo1985/PocketRM/releases"><img src="assets/github-downloads.svg" alt="GitHub 发布包下载总量"></a>
</p>

<p align="center">面向 Anbernic RG DS / RG DS Plus + BananaOS 的 RPG Maker XP / VX / VX Ace 运行时——把游戏放进 <code>roms/rpgss/</code>，主菜单原生货架直接列出、选中即玩，按键对齐 EasyRPG；商店磁贴打开双屏游戏墙启动器（支持中文 / English），游戏内支持按住 R2 四倍快进。</p>

> **非官方声明。** PocketRM 是一款面向 BananaOS 的非官方应用，并非由 BananaOS 开发者制作、认可或支持，也不与其存在任何关联。支持与问题反馈请提交到本项目自己的 [issue 追踪器](https://github.com/xboo1985/PocketRM/issues)，而非 BananaOS 项目。

<p align="center"><a href="https://github.com/xboo1985/PocketRM/releases/tag/v0.3.5"><strong>v0.3.5 · 正式版</strong></a> · BananaOS 0.8.x</p>

<p align="center">
  <a href="https://github.com/xboo1985/PocketRM/releases/download/v0.3.5/PocketRM-v0.3.5-BananaOS-aarch64.zip"><strong>下载 ZIP · AArch64 · 18.4 MiB</strong></a> · <a href="#在-bananaos-上安装">安装</a> · <a href="#rtp-资源包可选">RTP 资源包</a> · <a href="THIRD_PARTY_NOTICES.md">来源与致谢</a>
</p>

## 这是什么

PocketRM 把 **RPG Maker XP / VX / VX Ace** 游戏放到掌机卡里，由 BananaOS 原生货架直接列出、选中即运行。引擎基于 [mkxp-z](https://github.com/mkxp-z/mkxp-z) 2.4.2（C++ / MRI Ruby 3.1.3，OpenGL ES 渲染，ALSA 音频），围绕这台仅 KMSDRM 的掌机做了裁剪适配。应用采用与同作者项目 [easyrpg-banana](https://github.com/xboo1985/easyrpg-banana) 相同的商店应用形态：装在 `/data/store/apps/pocketrm/`，通过 `systems.conf` 的 `[rpgss]` 段注册成原生系统，不走 Ports 菜单。

- **原生系统货架** —— `roms/rpgss/` 下的每个游戏文件夹或 `.zip` 都会出现在主菜单「RPG Maker」行，选中即直接启动。文件夹游戏不用改名、不用压缩：`auto-cover.py` 会自动生成 `<名字>.rgssdir` 占位文件，让货架把文件夹列出来。
- **标题画面自动封面（v0.2.7）** —— 缺封面的游戏从自己的标题画面提取：`auto-cover.py` 读取 `Data/System.rvdata2`（XP 为 `System.rxdata` / `System.rvdata`）里的 `@title1_name` / `@title_name`，在散装文件或 `Game.rgss3a` / `Game.rgss2a` / `Game.rgssad` 加密档案里定位 `Graphics/Titles1`（VX / VX Ace）或 `Graphics/Titles`（XP）的标题图，等比缩放成货架要求的 320×448 `media/box/<stem>.png`。有 `Titles2` 前景图时按同一比例叠在中央；XP 自定义标题画面（`Graphics/Pictures/Title-BG*.png`）作为兜底。**v0.3.1 起再加第四级抓图兜底**：`title1_name` 为空、标题画面由脚本动态绘制的游戏（如 BLACK SOULS），首次运行由 `patches/005-title-cover.rb` 在标题画面稳定时自动截图，退出后由 `auto-cover.py --compose-snap` 合成标准封面。已有正式封面不会被覆盖。
- **按键对齐 EasyRPG 与强制退出（热键守护已更新）** —— `launch-game.sh` 导出 `SDL_GAMECONTROLLERCONFIG`，键帽与同机 EasyRPG 一致：**A** 确定、**B** 取消/菜单、**Y** 冲刺（Shift）、**X** 附加键、**L/R** 翻页、十字键方向。游戏运行中同时按住 **F + Start**，由 PocketRM 自研热键守护 `bin/pocketrm-hotkeys.py` 发送 SIGTERM 强制退出并回到货架（退出码归 0，不弹崩溃提示）。已弃用 Game & Watch 专用的系统 `gw-hotkeys`，因此**单按 F 或单按 L2 均不会退出游戏**，F 键和 L2 键可以正常留给游戏内功能使用。
- **zip 缓存与存档落点** —— `.zip` 游戏解包到可写缓存（`roms/rpgss/.pocketrm-cache/<md5>/`），不写入游戏原目录。存档落在游戏所在卡的 `roms/savestates/rpgss/<游戏ID>/data/`；每局会写 `logs/launcher.log`（路径、RGSS 版本、生效配置、退出码、时长）和 `logs/session.log`（引擎输出，上一份保留为 `session.prev.log`）。
- **Win32API 兜底（v0.2.10）** —— RPG Maker 时代的游戏常用 `Win32API.new('kernel32' / 'user32', ...)` 做音量、假全屏、窗口技巧。mkxp-z 的 MiniFFI 在 DLL 不存在时直接抛 `RuntimeError`，而这发生在脚本加载阶段，游戏还没到标题画面就退出。`patches/000-win32-stub.rb` 现在通过 `mkxp.json` 的 `preloadScript` 先执行，把加载不到的库变成返回 0 的空操作；能加载的库仍走原实现。
- **Ruby 1.8 属性名兼容（v0.2.11）** —— 老 RGSS 脚本会写 `attr_accessor :$book1`：Ruby 1.8 不报错，Ruby 3.1 在脚本加载阶段抛 `NameError: invalid attribute name '$book1'`。`patches/001-ruby18-attrs.rb`（同样走 `preloadScript`）把 `$` 开头的名字从 `attr_accessor` / `attr_reader` / `attr_writer` 里过滤掉，其余照常定义；修复 2005 年的 RMXP 作品《黑暗圣剑传说》（`blackan`，`002:Game_Temp:58`）。
- **RTP 不进主包、改为单独资源包（v0.2.11）** —— 三套官方 RTP 合计约 250 MB，**不**打进应用 ZIP（主包仍是 11.4 MiB）。请到 Release 附件自行下载 `PocketRM-RTP-XP.zip` / `PocketRM-RTP-VX.zip` / `PocketRM-RTP-VXAce.zip`，解压到 `roms/rpgss/_rtp/{XP,VX,VXAce}/`；也可以把 ZIP 放到 `roms/rpgss/`，`launch-game.sh` 首次启动时会替你自动展开。详见 [RTP 资源包](#rtp-资源包可选)。
- **双卡 RTP 搜索（v0.2.11）** —— 两张卡上找到的 `_rtp`（`/run/sd2/roms/rpgss/_rtp`、`/data/roms/rpgss/_rtp`）都会进入 `mkxp.json` 的 `RTP` 数组，并写一行 `RTP: …` 进 `launcher.log`；旧版见到第一张卡的 `_rtp` 就停下，另一张卡上的 RTP 用不上。
- **脚本兼容修复（v0.2.6）** —— 游戏同时带 `Game.rgss3a` 和散装 `Data/Scripts.rvdata2` 时，把游戏目录放到 `mkxp.json` 的 `patches` 最前面，让散装兼容脚本覆盖档案里的旧副本；游戏自带 `mkxp.json` 作为基底合并。
- **内置运行时** —— 静态编译 Ruby 3.1.3p185、OpenAL-soft、SDL2_sound、theoraplay，加 `runtime/lib/` 里 11 个私有 SONAME 库；图形复用掌机系统 SDL2（双屏补丁版）与 SDL2_image，音频走 ALSA。
- **双屏游戏墙（v0.3.0 / v0.3.1 增强）** —— 从商店打开 PocketRM 磁贴进入双屏启动器：
  **上屏** 4 列 × 2 行封面墙（一屏 8 个，方向键移动、**L / R 循环翻页**（第一页与最后一页首尾相连）、
  X 按卡筛选（全部 / 卡 1 / 卡 2）、Y 进设置、A 启动、B 连按两次或 START 退出），**下屏**是选中游戏的
  详情页（引擎版本、卡位、体积、路径、简介、存档数与最近存档时间、RTP 就位状态、
  封面・缓存・字体・引擎判据体检、底部按键条），下屏支持触摸点选。它不碰 DRM，只把两帧 640×480 RGBA8888 写进系统现成的
  双屏桥接（`/dev/shm/easyrpg-app-top|bottom`）；启动游戏前先停桥接交出 DRM master，退出后自动重开
  ——这也是游戏运行时下屏保持黑屏的原因。系统货架图标仍然直启游戏，启动器是纯增量。
- **首次选语言与中英双语界面（v0.3.1）** —— 参考 EasyRPG 方案：首次打开启动器（`settings.json` 尚未记录 `language` 时）弹出双屏语言选择页，可选**中文 / English**；选完写入 `settings.json` 的 `language` 字段，之后启动不再弹。也可随时在启动器**设置页第 1 行「语言 / Language」**按 A 或左右方向键切换，界面与提示立即换语言。
- **精确引擎识别与内置简介库（v0.3.1）** —— `bin/engine_probe.py` 综合 `Game.ini`、RGSS 档案头与脚本特征识别 RGSS1 / RGSS2 / RGSS3，不再把非标准魔改包一律硬判为官方版本。下屏简介按四级顺序取值：用户在 `assets/gameinfo.json` `games` 段的自定义简介 → 内置精选中文简介 `gameinfo.json` → 内置 **1828 款**索引大库 `assets/rmdb.json`（按索引精确匹配，绝不模糊猜配防张冠李戴），并在右下标注来源（自定义 / 内置 / RMDB / 未收录）。
- **按住 R2 四倍快进（v0.3.1）** —— `bin/pocketrm-hotkeys.py` 非独占监听手柄，**按住 R2** 写倍率状态，`patches/004-r2-fast-forward.rb` 把 `Graphics.frame_rate` 提到 4 倍并开启 `frameskip`（松开即恢复原帧率；音乐音高速度不变），**右上角显示 `▶▶ 4x` 角标**。L2 与 R2 完全解耦，L2 可继续留给游戏自身功能。
- **游戏内系统音量 OSD（v0.3.1）** —— 游戏运行中按物理音量键时，`patches/003-volume-osd.rb` 监听系统 `/run/banana/osd`，在游戏画面上叠出与 BananaOS 一致的蓝色音量条，2.5 秒自动消失，跨场景不中断（可用 `POCKETRM_VOLUME_OSD=0` 关闭）。
- **按键守护与多手柄修复（v0.3.1）** —— 单按 **F** 或单按 **L2** 不会强退游戏，**F + Start** 同时按住才退出并回到货架（不再弹「游戏崩溃」假提示）；修复手柄节点按字典序误选 `event10` 的问题，改为按 `eventN` 数字序发现并同时监听多个手柄节点；启动器内按 F 也不会误退出。
- **RTP 与配置健壮性修复（v0.3.1）** —— 游戏与 RTP 目录在卡 1（`/data/roms/rpgss`）或卡 2（`/run/sd2/roms/rpgss`）都能识别；只建了空目录骨架、没有 `Graphics` 素材文件的「空壳 RTP」会被自动跳过并写进 `launcher.log`；修复无 `settings.json` 时默认画面缩放未走最近邻、默认存档自动备份未生效的问题；每次启动前清理旧的补丁副本避免残留干扰。
- **游戏兼容与闪退修复（v0.3.1）** —— 扩充 `000-win32-stub.rb` 的 Win32API 空桩并修复 `mkxp.json` 合并时相对路径错位，修复 Fanastasis（user32 假全屏桩）等游戏的启动失败/闪退；用纯 Ruby 实现 INI 读写让 King Exit 音量读取拿到正确默认值（修复 King Exit 无声与启动报错）；`002-viewport-dispose.rb` 自动清理场景切换未释放的 Viewport，缓解 King Exit 等游戏长时间运行/切场景闪退；启动器内启动游戏与返回主界面的 DRM / KMSDRM 交接循环已修复；字体注册自动兼容 `Font/` 单数目录并映射常见中文字体到融合像素字体。
- **系统货架图标 + 幂等安装/卸载** —— `install.sh` 逐字节保留地把 `[rpgss]` 合并进 `systems.conf`，用 `shelf-icon.py` 把 `icons.rpgss` 写入当前主题 json，并在两卡创建 RTP 目录。`uninstall.sh` 反向还原注册并移除应用，游戏、存档与封面全部保留。
- **安装无需编译器** —— 辅助脚本全部是纯 Python 3 + ctypes，无 pip 依赖。

## v0.3.5 最近修改（2027-01-02）

- **补回缺失的 11 个私有运行时库**：官方 v0.3.4 ZIP 的 `runtime/lib/` 为空（漏了 `libphysfs`、`libfreetype`、`libpng16` 等 11 个 `.so`），在系统无同名库的机器上会导致游戏无法启动。问题安装包 v0.3.3 / v0.3.4 已撤回，请直接使用 v0.3.5。
- **黑屏有背光的根因与修复**：0.3.4 启动器和 DRM 桥代码本身在 BananaOS 0.8.3 真机上可正常运行；黑屏主因是孤儿桥残留——旧 `uninstall.sh` / `store-remove.sh` 只删文件不杀进程，若 PocketRM 后台残留或在运行中卸载/覆盖，孤儿 `easyrpg-app-bridge` 会继续独占双屏 DRM master 推全黑帧，菜单无法回屏。v0.3.5 在卸载/商店移除时先停残留进程；启动前清理无主孤儿桥（`PPid=1`）；退出与异常 `_bail` 时执行 TERM→KILL 确认退出、清理子进程并留足 DRM 释放缓冲后再交还菜单。
- **更稳妥的升级方式**：先完全退出 PocketRM 并卸载旧版，再安装 v0.3.5（`roms/rpgss` 下的游戏、封面和存档均保留）；不要在程序运行时覆盖/卸载，也尽量避免长按电源硬关机（硬关机还会造成 exFAT 脏挂载）。
- **轻量持久化错误日志与打包防呆**：仅在发生未捕获异常/段错误时写 `/data/banana/logs/pocketrm-picker.err`，桥日志写 `pocketrm-app-bridge.log`（无看门狗、无自动关程序、无周期堆栈采样）。`build-package.sh` 新增 `runtime/lib` 非空强制检查与出包复核。已在 RG DS Plus（BananaOS 0.8.3）真机全流程验证，并通过 QEMU aarch64 17/17 测试。

## v0.3.4 最近修改（2026-12-31 / 2027-01-01）

- **启动器字体可换、支持自己加字体（与游戏字体解耦）**：启动器默认字体由像素体改为随包内置的 **思源黑体 Noto Sans SC Medium**（SIL OFL 1.1，清晰非像素），不再和游戏共用像素字体。设置页新增 **「启动器字体」**（按 `A` 或 `← →` 循环切换，立即生效并保存，选中时下方框显示实时预览句，可随时切回原 `Fusion Pixel` 像素体）与 **「扫描新字体」**。把 `.ttf` / `.otf` 放进卡 1 `/data/roms/rpgss/fonts/` 或卡 2 `/run/sd2/roms/rpgss/fonts/`（目录与说明文件自动生成），按 `Y` 进设置页会自动扫描，也可手动按 `A` 重扫。坏字体拒绝切换、已删字体自动回退默认；无中文字形会标注「·无中文」。原「字体大小」更名为 **「游戏字号」**，只作用于游戏，不再与启动器字体混淆。
- **设置页扩为 12 行**：改用 `SETTINGS_KEYS` 键名驱动显示与操作，消除手写行号错位；「在线安装 RTP」移至第 11 项；行距收紧，预览/提示框与底栏不重叠。
- **修复从启动器/货架启动游戏数秒内闪退（合并 v0.3.3 后已验证的修复）**：清理上屏进程时跳过 picker 祖先链，避免 SIGTERM 处理函数 `killpg` 误杀刚拉起的游戏；启动前清理残留 RetroArch 对独占声卡（ALSA `hw:1`）的占用，避免 OpenAL 打不开设备导致引擎静默退出 0。

## v0.3.3 最近修改（2026-12-30 / 2026-12-31）

- **启动器内在线安装 RTP（设置 → 在线安装 RTP）** —— 缺 RTP 的游戏不再需要手动下载：启动器设置页第 11 项进入安装子页，列出 XP / VX / VXAce 三套官方素材包（GitHub Release 附件，20~193 MB）与安装状态，按 A 后台线程下载（直连失败自动换加速镜像）→ SHA256 校验 → 解压到卡内 `roms/rpgss/_rtp/<ENG>/`，无需重启即生效；下载进度实时显示，可按 B 返回后台继续。缺 RTP 的游戏在信息页（橙字提示）、退出提示条与崩溃归因（ENOENT）三处都会引导到该入口。另新增 `packaging/tools/auto-test.py` 掌机全自动回归测试器（launch 触发 → 内存/日志采样 → 热键注入退出 → 证据回收）与 `028-autoshot.rb` 画面取证补丁。
- **P0/P1 闪退归因与内存观测** —— `launch-game.sh` 精确区分内核 OOM（`137` + `dmesg Killed process <GPID>`）与菜单关闭，标记 `139` 为原生 SIGSEGV、`138/140` 为外部误发 USR1/USR2，并落盘 `dmesg-oom.txt`、`last-line.txt`（`026-crash-tracepoint.rb` 的异常脚本行号）与 `bin/pocketrm-memwatch.py` 采样的 `VmRSS/Shmem` 峰值（`logs/mem.csv`）；可选 `027-bitmap-profile.rb`（`POCKETRM_MEM_PROFILE=1`）统计大尺寸 `Bitmap.new` 分配热点。新增 `packaging/tools/soak-test.sh` 无人值守压测与 `packaging/tools/qemu-test.py` QEMU 一键回归。
- **摇杆虚拟鼠标（`025-virtual-mouse.rb`）** —— 《魔力宝贝单机版》等 RPG Maker XP 游戏的鼠标光标与点击完全依赖 Windows `user32`（`GetCursorPos` / `ScreenToClient` / `GetKeyState`），而掌机 Linux 下 `000-win32-stub.rb` 只能将它们兜底为 0，导致光标恒停在 `(0,0)`、无法点击。`bin/pocketrm-hotkeys.py` 现读取 RG DS Plus **唯一物理摇杆** `ABS_X`/`ABS_Y`（±1800；未焊接的 `ABS_RX`/`ABS_RY` 空 ADC 通道会随左摇杆漂移，绝不读取），加死区与非线性曲线按约 60Hz 积分出 640×480 逻辑坐标，与摇杆按下/L2 点击状态一起原子写入 `$POCKETRM_VMOUSE_STATE`；`025-virtual-mouse.rb` 在游戏脚本加载前接管鼠标 Win32API，驱动游戏原有 `Mouse` 模块，游戏脚本零改动。按键：**摇杆=移动光标、按下摇杆（L3/R3 任一，兼容单摇杆机型只报其中一个）=鼠标左键、L2=鼠标右键、SELECT+L=开关虚拟鼠标**（默认开；关闭后摇杆恢复方向键）。复用现有热键守护进程，不额外起进程、不 grab 手柄、不依赖 uinput。

## v0.3.2 最近修改（2026-12-30）

基于 **RG DS Plus / BananaOS 0.8.1 真机验证**（RPG Maker XP《魔力宝贝单机版》477 个脚本、《King Exit》）的适配与稳定性定版：

- **上屏 1024×768 原生分辨率定版** —— `launch-game.sh` 从 KMS（`card0-DSI-2/modes`）读取面板原生模式，写入 `mkxp.json` 的 `defScreenW/H=1024×768`，并对大屏 RGSS1 游戏启用 `enableHires=true` + `framebufferScalingFactor=1.6`（`1024/640`）。引擎以真实 1024×768 帧缓冲渲染，把脚本的 640×480 逻辑坐标等比放大 1.6 倍铺满上屏，无裁切、无黑边、无二次缩放失配；不能只设 `defScreenW/H` 而关闭 `enableHires`（那样帧缓冲仍为 640×480，按 1024×768 布置的标题立绘会被放大裁切，已由真机抓帧证实）。启动前同时清理抢占上屏的 CananaFileManager `menu.py` / 双屏桥接 / 启动器等进程，并向 `/run/banana/game.pid` 声明本游戏 PID 完成 DRM 让屏。
- **掌机功能键补齐（引擎原生键位表）** —— 新增 `bin/gen-keybindings.py`，每次启动生成 mkxp-z 原生 `keybindings.mkxp<VER>`，保留全部默认绑定并追加 **SELECT→Ctrl+Shift**、**START→F8**、**F(Guide)→F5**，覆盖游戏脚本使用的 `Input::CTRL` / `SHIFT` / `F8` / `F5`；A/B/X/Y/L/R、十字键、L3/R3、R2 四倍快进与 F+Start 退出不变，实机 evdev→SDL→RGSS 全链路验证通过。
- **Ruby 1.8 / RGSS1 脚本兼容补丁链（012–024）** —— 新增 13 个字节级保真 `preloadScript` 补丁（`$RGSS_SCRIPTS` 全程按 ASCII-8BIT 处理，GBK / Shift_JIS 原字节不变）：裸 `else`→`ensure`、Ruby 1.8 遗留语法与非法 UTF-8 字节序列、基于内置 AST 的顶层 `@ivar` / 顶层 `@@cvar` 改写（Ruby 3.1 冻结顶层 `self=nil`）、`Thread.critical=` 空操作垫片、Windows DLL/内存挂钩兼容、缺失 `alias update` 与 `Input.update` 递归修复、`Object#id`→`object_id` 别名。离线校验：477/477 脚本全量编译 0 失败，全量加载仿真 0–398 零异常进入 `399:Main`。
- **性能优化：抑制高频全量 GC（021-gc-tune.rb）** —— 改写游戏自带 `004:RM内存自动清理脚本`（`GC_FREQ 1→30`、`GC_TRANSITION true→false`、`GC.start` 改增量 `full_mark: false, immediate_sweep: false`），消除 MRI Ruby 3.1 GVL 下每秒一次约 100~160ms 的全量 GC 停顿；GC 线程 CPU 从 16% 单核降至 0，会话日志 1415 行 → 152~464 行。
- **创建角色 OOM 闪退修复（022-minimap-memfix.rb）** —— 按字节替换 `295:小地图★改~~~~~#make_all_map`：直接画到 640×640 目标位图、逐格 `stretch_blt` 并在 z=2 向下遇到首个有效图块即停，去掉 3200×3200 临时位图（hires 下含孪生位图约 82MB）与 3 万次双写 blt。此前 Panfrost 瞬态 GEM BO 积压使 shmem 冲到 461MB 触发内核 OOM killer 杀进程；实机峰值 **461MB → 252MB**，稳定 193~219MB，顺利进入地图 903，1024×768 画面与视觉效果不变。
- **Ruby 1.8→3.1 全面兼容审计与长时行走崩溃修复（023 / 024 + 补丁链优化）** —— 对 477 个脚本（128636 行 / 4.32 MB）做语法、API、语义、编码四类静态扫描与逐点复核：确认真实移除 API 仅 `Object#id` / `Object#type` / `Thread.critical=` 与非法 UTF-8 字节（012–014、017、020、023 完整覆盖），`String#each` / `String#to_a` / `Array#choice` / `Hash#index` / `Object#taint` / `File.exists?` / `URI.escape` / 冻结 `Symbol#to_s` 修改 / 块变量遮蔽均为 0 处。`023-ruby18-object-type.rb` 恢复 `Object#type`→`class` 别名，修复实机行走约 16 分钟后 `272:人物跟随:370` 的 `nil.type` NoMethodError 闪退；`024-ruby18-text-width.rb` 修复 136 脚本 40 处中文帮助文本 `text.size*6` 因 UTF-8 字符计数导致的宽度减半（改为非 ASCII 按双半宽单位计）。同时把 015/016 两次全量 AST 遍历合并为单次并加字节预筛、013 加预筛，补丁链启动耗时 **971.5 ms → 601.9 ms（-38%）**，改写结果完全等价，477/477 全量编译 0 失败、离线加载仿真 0–398 零异常，真机进地图连续走图 shmem 峰值 112MB / 零异常。
- **启动器与视口细节** —— 缩小 `bin/pocketrm-picker.py` 上屏封面下文字号；`002-viewport-dispose.rb` 改为仅 RGSS3 生效，不再打断 XP 的 Sprite 释放链，修复《King Exit》中途 `disposed sprite` 闪退。

## 启动器界面预览

以下图片全部来自 **QEMU BananaOS 模拟环境中的启动器实渲染截图**（测试游戏条目与自动封面仅作界面演示，非合成示意图）：

| 首次启动语言选择（上屏 · 中文选中） | 首次启动语言选择（上屏 · English 选中） |
|---|---|
| <img src="docs/screenshots/lang-pick-zh-top.png" alt="首次语言选择上屏：中文"> | <img src="docs/screenshots/lang-pick-en-top.png" alt="首次语言选择上屏：English"> |

| 语言选择列表与说明（下屏） | 中文游戏封面墙（上屏） |
|---|---|
| <img src="docs/screenshots/lang-pick-bottom.png" alt="语言选择下屏"> | <img src="docs/screenshots/grid-zh-top.png" alt="中文游戏封面墙"> |

| 英文游戏封面墙（上屏） | 英文游戏详情页（下屏） |
|---|---|
| <img src="docs/screenshots/grid-en-top.png" alt="英文游戏封面墙"> | <img src="docs/screenshots/detail-en-bottom.png" alt="英文游戏详情页"> |

| 英文设置页 · 第 1 行 Language（下屏） | 按 A 一键切回中文设置页（下屏） |
|---|---|
| <img src="docs/screenshots/settings-en-bottom.png" alt="英文设置页"> | <img src="docs/screenshots/settings-zh-bottom.png" alt="中文设置页"> |

### 设备支持

- **Anbernic RG DS Plus** —— 在 BananaOS 0.8.1 上完成真机验证（货架启动、zip 版 VX Ace 游戏、文件夹版 XP 游戏、封面、F + Start 强制退出）。
- **Anbernic RG DS** —— 同一份 aarch64 商店包与相同安装流程；未在真机单独验证，欢迎有设备的用户反馈。

## 在 BananaOS 上安装

在 **RG DS / RG DS Plus**（BananaOS 0.8.1）上：

1. 下载 [v0.3.5 ZIP](https://github.com/xboo1985/PocketRM/releases/download/v0.3.5/PocketRM-v0.3.5-BananaOS-aarch64.zip)（18.4 MiB）。**从旧版升级：** 请先完全退出 PocketRM（含游戏），在文件管理器或商店里**卸载旧版后再安装 v0.3.5**（`roms/rpgss` 里的游戏、封面和存档都会保留），切勿在程序仍运行时覆盖安装或卸载；
2. 解压到第一张卡的 **`/data/store` 目录**。ZIP 顶层直接是 `apps/` 和 `tiles/`，没有 `store/` 外层，也没有 `roms/ports/`；
3. 若手动解压，建议再运行一次 `sh /data/store/install.sh`（自动补可执行权限并注册）；打开 **PocketRM** 磁贴，`launch.sh` 也会自动补注册并进入双屏启动器（首次打开先选中文或 English），系统货架「RPG Maker」行里的单个游戏图标仍是选中直启；
4. 把你自己的 RPG Maker XP / VX / VX Ace 游戏**文件夹**（含 `Game.ini` / `Game.rgss3a` / `Game.rgss2a` / `Game.rgssad`）或 `.zip` 包放到任意一张卡的 `roms/rpgss/`。ZIP 不含任何商业游戏；
5. 游戏需要 RTP 素材时，RTP 资源包要**自行下载并解压**，见 [RTP 资源包](#rtp-资源包可选)。

游戏版本按 `Game.ini` 的 `Library=` 识别（`RGSS1xx` → XP，`RGSS2xx` → VX，`RGSS3xx` → VX Ace）；没有 `Game.ini` 时按 `Game.rgss3a` / `Game.rgss2a` / `Game.rgssad` 判断。RTP 素材放到任意一张卡（SD2 或 `/data`）的 `roms/rpgss/_rtp/{XP,VX,VXAce}/`；**RTP 不在应用安装包里**。

## RTP 资源包（可选）

RPG Maker 官方运行库体积很大（XP 20 MB、VX 39 MB、VX Ace 193 MB，合计约 250 MB，几乎全是 PNG/OGG，再压缩也小不了多少），所以 PocketRM **不把它打进应用包**。需要 RTP 的玩家请**自行下载对应资源包并解压**——缺少 RTP 素材的游戏会在启动时报 `No such file or directory - Graphics/Titles1/Fountain`（举例）然后秒退。

Release 附件（KADOKAWA/Enterbrain 官方 RTP 原样重新打包）：

| 附件 | 引擎 | 解压后体积 | 解压到 |
|---|---|---|---|
| [`PocketRM-RTP-XP.zip`](https://github.com/xboo1985/PocketRM/releases/download/v0.2.11/PocketRM-RTP-XP.zip) | RPG Maker XP（RGSS1） | 20.3 MB | `roms/rpgss/_rtp/XP/` |
| [`PocketRM-RTP-VX.zip`](https://github.com/xboo1985/PocketRM/releases/download/v0.2.11/PocketRM-RTP-VX.zip) | RPG Maker VX（RGSS2） | 39.0 MB | `roms/rpgss/_rtp/VX/` |
| [`PocketRM-RTP-VXAce.zip`](https://github.com/xboo1985/PocketRM/releases/download/v0.2.11/PocketRM-RTP-VXAce.zip) | RPG Maker VX Ace（RGSS3） | 193.2 MB | `roms/rpgss/_rtp/VXAce/` |

选你要放的那张卡（SD2 或内置 `/data`），解压到 `roms/rpgss/_rtp/` 下，最终目录结构应为：

```
<卡>/roms/rpgss/_rtp/
├── XP/     {Graphics, Audio}
├── VX/     {Graphics, Audio, Fonts}
└── VXAce/  {Graphics, Audio, Fonts}
```

快速检查：`_rtp/VXAce/Graphics/Titles1/Fountain.png` 存在即 VX Ace 已就位。两张卡的 `_rtp` 都会搜索；只有空目录、里面没有 `Graphics` 素材的目录会被自动跳过（v0.3.1）。

省事做法：也可以不手动解压，直接把 `PocketRM-RTP-XP.zip` / `-VX.zip` / `-VXAce.zip` 放到 `<卡>/roms/rpgss/` 下，`launch-game.sh` 会在下次启动游戏时自动展开到 `<卡>/roms/rpgss/_rtp/<ENG>/`，并用 `<卡>/roms/rpgss/_rtp/.<ENG>.zip-stamp` 记住源 ZIP，不会重复解压。ZIP 文件名必须完全一致。

也可以直接从官方下载：`https://dl.komodo.jp/rpgmakerweb/run-time-packages/` 下的 `xp_rtp104e.exe`、`vx_rtp102e.zip`、`RPGVXAce_RTP.zip`（前两个是 Inno Setup 安装包，需要用 `innoextract` 解；解出来的目录放到 `_rtp/` 下时文件夹名必须是 `XP` / `VX` / `VXAce`）。

## 按键说明

**启动器内（双屏启动器）：**

| 按键 | 功能 |
|---|---|
| 十字键 / 左摇杆 | 移动选择 / 菜单上下移动、左右调节数值 |
| L / R（肩键） | 游戏列表**循环翻页**向左 / 向右（第一页与最后一页相连） |
| A | 启动选中游戏 / 确认当前设置项 |
| X | 切换卡位筛选（全部 → 卡 1 → 卡 2） |
| Y | 打开设置页 |
| B | 设置页：保存并返回列表；列表页：**0.6 秒内连按两次**退出启动器 |
| START | 退出启动器（设置页会先保存设置） |
| F | 启动器内忽略（防误触退出）；首次语言选择页除方向键与 A / START 外均不响应 |
| 下屏触摸 | 语言页点选/确认语言；设置页点行执行、底部键位条可直接点按 |

**游戏内：**

| 按键 | 游戏内功能 |
|---|---|
| A | 确定 |
| B | 取消 / 打开菜单 |
| Y | 冲刺（Shift） |
| X | 附加键（X 键） |
| L / R | 上一页 / 下一页 |
| **R2（按住）** | **4 倍快进**（右上角显示 `▶▶ 4x` 角标，松开恢复 1x；可用 `POCKETRM_FF=0` 关闭） |
| SELECT / START / F | 额外功能键 `Ctrl+Shift` / `F8` / `F5`（由 `bin/gen-keybindings.py` 生成原生键位表，供脚本菜单、自动存档、截图使用） |
| 物理音量键 | 调节系统音量并在游戏画面上显示系统音量条 OSD |
| 十字键 | 方向 |
| **摇杆 / 按下摇杆 / L2（虚拟鼠标，v0.3.3）** | 移动光标 / 鼠标左键（L3 或 R3 任一，适配单摇杆机型）/ 鼠标右键（L2）（供《魔力宝贝》等依赖 Windows 鼠标 API 的游戏使用）；**SELECT+L** 开关虚拟鼠标（默认开；关闭后摇杆恢复方向键） |
| **F + Start**（同时按住） | 强制退出并回到货架（单按 F 或 L2 不会退出） |

## 说明

- **封面** —— 后台扫描不会覆盖已有的 `media/box/<stem>.png`。想用当前的标题画面提取逻辑重新生成，执行 `python3 /data/store/apps/pocketrm/bin/auto-cover.py --force`（加 `--dry-run` 只列出待处理的游戏）。游戏需要可读的 `System` 数据文件和 `Graphics/Titles*` 下的标题图，否则不生成封面。
- **卸载** —— `sh /data/store/apps/pocketrm/uninstall.sh` 会还原 `systems.conf`、`settings.conf` 与主题图标映射，再删除磁贴与应用文件；`roms/rpgss/` 里的游戏、存档、缓存与封面保留。日志在 `/data/roms/rpgss/.pocketrm-cache/`。
- **性能** —— `[rpgss]` 系统段使用 `perf = balanced`。VX Ace 重型标题画面在 1 GB 内存下较紧张。
- **压缩格式与画面输出** —— 游戏包支持 `.zip` 与散装文件夹（7z / rar / squashfs 暂不支持）；游戏画面走上屏，运行期间双屏桥接让出 DRM，下屏保持黑屏，游戏退出后恢复系统画面。
- **构建记录** —— 工具链、meson 选项、本地补丁与运行时 DT_NEEDED 清单见 [BUILD.md](BUILD.md)；引擎版本与运行时哈希见 Release 说明和下表。

### 固定运行时

| 项目 | 值 |
|---|---|
| 引擎 | mkxp-z 2.4.2（提交 `a8f9d9ee`，GLES 后端） |
| 内置 Ruby | 3.1.3p185 |
| 运行时主程序 | `runtime/mkxp-z`，19,423,928 字节 |
| 运行时 SHA256 | `e881856e9149762d4c4318547470b016a68bdb756581f52f812687a40ee45c0c` |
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
├── assets/                       # Logo 与 README 版本徽章（current-release.svg）
├── docs/screenshots/             # README 引用的启动器实渲染截图
├── packaging/                    # v0.2 商店应用打包层
│   ├── build-package.sh          # 组装 apps/ + tiles/、zip、生成 SHA256SUMS
│   ├── install-package.sh        # ZIP 根目录的手动安装脚本
│   ├── app/
│   │   ├── launch.sh / launch-game.sh / install.sh / uninstall.sh
│   │   ├── bin/gen-keybindings.py    # mkxp-z 原生手柄键位表生成
│   │   ├── bin/merge-systems.py  # [rpgss] 段安全合并 / 移除
│   │   ├── bin/auto-cover.py     # 标题图提取封面 + 游戏内截图合成封面
│   │   ├── bin/pocketrm-picker.py    # 双屏游戏墙启动器（中/英双语、设置页）
│   │   ├── bin/engine_probe.py       # RGSS 引擎版本识别与判据说明
│   │   ├── bin/pocketrm-hotkeys.py   # 手柄热键守护（F+Start 退出、R2 4x 状态）
│   │   ├── bin/pkm-bridge-wrap       # 启动器双屏桥接包装脚本
│   │   ├── bin/shelf-icon.py     # 主题图标映射安装 / 还原
│   │   ├── bin/unpack-game.py    # zip 嵌套目录定位与平铺解包
│   │   ├── assets/gameinfo.json  # 内置精选游戏简介 + 用户自定义简介层
│   │   ├── assets/rmdb.json      # 内置 1828 款游戏简介索引库
│   │   └── patches/              # 全局 Ruby 补丁（Win32API 桩、音量 OSD、R2 快进、封面抓图等）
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