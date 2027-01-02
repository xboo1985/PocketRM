# Changelog

本项目遵循 [语义化版本](https://semver.org/lang/zh-CN/)。

## [0.3.5] - 2027-01-02

### 修复：黑屏有背光（孤儿双屏桥占死 DRM）与 v0.3.4 安装包漏运行时库

- **补回 11 个私有运行时库**：v0.3.4 安装包的 `apps/pocketrm/runtime/lib/` 为空（漏打包 `libphysfs.so.1`、`libfreetype.so.6`、`libpng16.so.16`、`libogg.so.0`、`libvorbis*.so*` 等 11 个 `.so`），部分机器上 `mkxp-z` 无法启动游戏，建窗失败重试期间双屏黑屏。本版恢复完整 11 个私有 `.so`（与 `BUILD.md` 所列清单一一对应），`launch-game.sh`、`mkxp-z` 二进制与 `pkm-bridge-wrap` 保持与官方构建一致。
- **为什么之前 0.3.2 / 干净安装的 0.3.4 能玩，覆盖安装后却黑屏有背光**：0.3.4 的启动器、双屏桥和游戏交接逻辑本身在 BananaOS 0.8.3 真机上可正常工作（真机验证：语言页 → 游戏网格 → 启动游戏 → F+Start 回启动器 → START 回菜单全通）。真正的黑屏来自残留孤儿桥：旧的 `uninstall.sh` / `store-remove.sh` 只删目录不杀进程，若 PocketRM 在后台残留或卸载/覆盖时仍在运行，孤儿 `easyrpg-app-bridge` 会继续独占两块 DSI 屏 DRM master 并推全黑帧，而桥设计是启动先铺黑帧，于是表现就是“黑屏、有背光”，菜单拿不到屏幕无法回屏。pstore 多次记录也证实并非内核 panic（均只有正常软件重启的 41B `reboot: Restarting system`）。
- **启动前清理孤儿桥（`launch.sh`）**：在无活跃 PocketRM picker 时，自动清理已被 init 收养（`PPid=1`）的残留 `easyrpg-app-bridge` 孤儿桥（TERM → 0.5s → KILL），只清无主孤儿桥，不影响正常运行的进程。
- **退出兜底强化（`launch.sh`）**：picker 退出后核对 pid 文件指向的进程确为桥进程（防误杀复用 PID），连同其直接子进程先 TERM 循环等待最多 1.5s，未退再 KILL，并留 0.2s 给内核释放 DRM master 后清理 pid 与 `/dev/shm/easyrpg-app-*` 再退出交还菜单。
- **异常退出清理完整化（`pocketrm-picker.py` `_bail`）**：改为复用 `Bridge.stop()` 的完整停桥流程（TERM→等待→KILL→回收子进程→清 SHM/pid→0.2s 缓冲），不再只发一次 TERM 就删除 pid 文件（此前删掉 pid 文件后 `launch.sh` 兜底也找不到桥）。
- **卸载/商店移除先停残留进程**：`uninstall.sh` 与 `store-remove.sh` 在删除程序目录前先停止残留的 PocketRM picker、`launch.sh` 以及 pid 文件对应的桥和孤儿桥，清理 pid 与 SHM，避免卸载后孤儿桥推黑帧黑屏。
- **持久化轻量诊断日志**：桥日志和 Python 未捕获异常/段错误（faulthandler）写入 `/data/banana/logs/pocketrm-app-bridge.log` 与 `/data/banana/logs/pocketrm-picker.err`（不可写时回退 `/tmp/`）。无看门狗、无定时自动关闭、无周期性堆栈采样线程。
- **打包脚本防呆（`packaging/build-package.sh`）**：强制检查 `runtime/lib/` 至少含一个 `.so*`，为空直接非零退出；补齐 `mkxp-z` 和 `.so` 的 POSIX 可执行权限位；打包后用 Python `zipfile` 复核 zip 内 `runtime/lib` 非空，杜绝再次出现漏库安装包。
- **安装说明**：升级旧版建议先在完全退出 PocketRM 的状态下卸载旧版再安装新版（游戏、封面、存档均在 `roms/rpgss` 保留），避免在程序运行时覆盖或卸载。
- **验证**：BananaOS 0.8.3 / RG DS Plus 真机全流程验证通过；QEMU aarch64 测试套件 17/17 通过（正常启停与清场、孤儿桥预清理、无视 TERM 的顽固桥强杀兜底、`_bail` 异常释放桥与 DRM、带残留进程卸载清理），AST 校验确认 `Bridge` 类与界面/游戏启动核心函数与官方 0.3.4 完全一致。

## [0.3.4] - 2026-12-31 / 2027-01-01

### 新增：启动器界面字体切换与自定义字体目录（2027-01-01）

- **启动器字体与游戏字体解耦**：启动器默认字体由融合像素体改为随包内置的 **思源黑体 Noto Sans SC Medium**（SIL OFL 1.1，许可证 `fonts/OFL.txt`），不再受游戏内部字体映射影响，清晰易读；原像素体 `Fusion Pixel` 仍保留在候选列表里可手动切回。
- **设置页新增「启动器字体」与「扫描新字体」**：原「字体大小」更名「游戏字号」（仍只调游戏字号，不动启动器字体）。「启动器字体」支持 `A` / `← →` 循环切换并立即生效、实时保存到 `settings.json` 的 `launcher_font`，选中该行的下方框显示中英数字预览句；切换时自动重开字体并释放旧文字纹理缓存，坏字体/损坏文件拒绝加载并保持原字体，已保存字体文件被删除时自动回退内置默认。
- **自定义添加字体**：自动在卡 1 `/data/roms/rpgss/fonts/` 与卡 2 `/run/sd2/roms/rpgss/fonts/`（兼容 `Fonts`）创建目录并写入说明文件；用户放入 `.ttf` / `.otf` 后按 `Y` 进设置页会自动扫描，也可按「扫描新字体」立即重扫。字体经魔数初筛 + `TTF_OpenFont` 实开过滤，不含中文字形的候选会标注「·无中文」/ `(no CJK)`；系统 `/usr/share/fonts` 中的字体检索前 80 个作为补充。
- **设置页扩为 12 行**：新增 `SETTINGS_KEYS` 字符串键统一驱动行显示、调整与 A 键动作（不再依赖易错的手写行号），行高调整为 `24`、步距 `28`，最后一行底边 `y=376`、提示/预览框 `386..420`、底栏顶 `426`，互不重叠；「在线安装 RTP」移至第 11 项，子页入口同步按 key 定位。
- 验证：Python 语法检查、两份安装脚本 `bash -n` 通过；ctypes 桩模拟 SDL2_ttf 的 9 项功能单测全通过（默认字体、12 行布局与键位映射、双卡扫描与坏文件过滤、无中文标注、拒切坏字体与按路径缓存、持久化往返、删字体回退、预览与提示框绘制、英文标签）。

### 修复：从启动器/货架启动任何游戏都在数秒内"闪退"（两层根因）

- **根因一（v0.3.2 引入）：launch-game.sh 的"释放上屏"冲突清理误杀自己的父进程 picker**。货架直启（`pocketrm-picker.py <游戏路径>`）与启动器选游戏都以 picker 为父进程；v0.3.2 把 `*pocketrm-picker.py*` 加入 DRM 冲突 kill 清单后，启动器杀 picker → picker 的 SIGTERM 处理器（`_on_sig`）在 `launch_game` 的 `except BaseException` 分支里 `os.killpg` 把刚启动的 launch-game.sh 整组反杀——游戏从未启动、store-app 状态 0 退出、菜单闪回。修复：启动器先收集祖先 PID 链（/proc 逐级 PPid），kill 循环一律跳过祖先；非祖先的残留 picker 仍照杀（其信号处理器会顺带停桥接、释放 DRM master，行为不变）。
- **根因二（环境）：EasyRPG 的 RetroArch 实例泄漏后独占音频，所有游戏 3 秒内静默退出 0**。asound.conf 的 default 播放走 banana_eq → hw:1 直连（无 dmix、独占）；一个泄漏的 retroarch（菜单已回但进程仍活）持有 pcmC1D0p 后，OpenAL `alcOpenDevice` 失败，mkxp-z 走 engine/src/main.cpp:662 的致命初始化路径 `SDL_DestroyWindow+return 0`——退出码为 0，归因完全不显眼。修复：启动器在启动引擎前扫描持有 `/dev/snd/pcm*` 的 retroarch 进程（此时必然处于无游戏状态，属泄漏），先 TERM 1.5s 再 KILL，并落日志 `音频被残留进程占用…清理泄漏的 retroarch`。
- **验证（真机）**：《魔女之家 ver1.09a 简体中文版》（RPG Maker VX / Game.rgss2a）完整跑通——标题画面（RPG MAKER VX logo/木桁架房屋背景/中文菜单「从头开始·继续·结束」）渲染正常，游戏内截图 5 张，F+Start 热键干净退出、banana-ui 菜单恢复；峰值 VmRSS 82.5MB、最低可用内存 401MB、OOM 增量 0；带音频清理逻辑回归一轮 clean-exit。
- **配套**：`auto-test.py` 的 /run/banana/launch 触发改为临时文件 + 原子 rename（banana-ui 轮询该文件，open("w") 的截断窗口会让它读到空路径并记 `no game at `）；banana-ui 库对新拷入游戏的重扫仅在菜单 HOME 界面执行（2s 防抖），新游戏入库需回到主界面一次。

## [0.3.3] - 2026-12-30

### RTP 在线安装：缺 RTP 的游戏可在启动器内一键补齐素材（2026-12-31）

- **设置页新增「在线安装 RTP」**：设置第 9 项进入安装子页，列出 XP / VX / VXAce 三套官方素材包（GitHub Release v0.2.11，20~193 MB）与各自安装状态；按 A 后台线程下载（直连 GitHub 失败自动尝试 ghfast.top / gh-proxy.com 加速镜像）→ SHA256 校验 → 防 zip-slip 检查 → 解压到卡内 `roms/rpgss/_rtp/<ENG>/`（优先卡 2 外置 SD，含剩余空间预检），完成后自动复核所有游戏的 RTP 状态并刷新界面；下载进度条实时显示，可按 B 返回、任务后台继续。
- **缺 RTP 提示闭环**：游戏信息页 RTP 行缺素材时橙字显示「缺少 X 资源 · 设置内在线安装」；游戏退出后若未弹崩溃提示则显示「该游戏缺少 X RTP 素材…可在 设置→在线安装 RTP 补齐」8 秒；`launch-game.sh` 退出归因时对「RTP 缺失 + Errno::ENOENT」崩溃在 `reason=` 前附加可执行的安装指引。

### 摇杆虚拟鼠标：修复《魔力宝贝》鼠标无法使用

- **`025-virtual-mouse.rb` + 热键守护扩展**：《魔力宝贝》390/403/406/410 的 66RPG「完整鼠标系统」完全通过 `user32` 的 `GetCursorPos` / `ScreenToClient` / `GetKeyState` / `ShowCursor` 读取光标与按键，原有 `000-win32-stub.rb` 在 Linux 上只能返回 0，导致游戏内鼠标精灵固定在 `(0,0)` 且左右键永不触发。`bin/pocketrm-hotkeys.py` 在同一进程内读取 RG DS Plus 唯一物理摇杆 `ABS_X`/`ABS_Y`（±1800；忽略随左摇杆漂移的未焊接 `ABS_RX`/`ABS_RY` 空 ADC 通道），经死区 220 与 1.4 次幂曲线按约 60Hz 积分出 640×480 逻辑光标，连同摇杆按下（L3/R3 任一）与 L2 状态原子写入 `$POCKETRM_VMOUSE_STATE`；`025-virtual-mouse.rb` 通过 `Win32API.singleton_class.prepend` 优先接管鼠标函数：`GetCursorPos` 写入 `pack('ll')` 缓冲并返回 1、`ScreenToClient` 返回 1、`GetKeyState(0x01/0x02)` 按下返回 `-128`（满足 `left_down[7] == 1`）、`GetAsyncKeyState` 返回 `-32767`（满足全键盘脚本 `& 0x01 == 1`）。
- **按键映射**：摇杆移动光标、**按下摇杆（L3 `0x13d` / R3 `0x13e` 任一，RG DS Plus 单摇杆只报其一）= 鼠标左键**、**L2 = 鼠标右键**、**SELECT + L = 开关虚拟鼠标**（默认开启，关闭后摇杆恢复方向键）。不额外起进程、不 `EVIOCGRAB`、不依赖 `/dev/uinput`，对不使用鼠标 Win32API 的游戏零影响。
- **启动器对接**：`launch-game.sh` 导出 `POCKETRM_VMOUSE_STATE` 并把 `--vmouse-state` 传给热键守护，退出时清理状态文件，避免下一次启动读到旧光标。状态文件按启动器 PID 命名（`/tmp/pocketrm-vmouse.$$.state`），避免货架与手工启动并发时后一个实例退出误删前一个实例的光标状态。
- 同时纳入 v0.3.2 发布后完成的 `023-ruby18-object-type.rb`、`024-ruby18-text-width.rb` 与 Ruby 1.8→3.1 补丁链优化（详见下方 v0.3.2 条目中的对应说明）。

### P0/P1 稳定性观测与内存画像（2026-12-31）

- **退出码精确归因**：`launch-game.sh` 不再把 `137` 一律当作「菜单关闭」——结合 `dmesg` 中 `Killed process <GPID>` 精确区分内核 OOM 与菜单收尾；`139` 标为 SIGSEGV 原生崩溃、`138/140` 标为外部误发 USR1/USR2，所有异常退出均写 `game_crash` 状态并附 `dmesg-oom.txt` 与 `last-line.txt` 最后异常位置。
- **运行期内存采样**：新增 `bin/pocketrm-memwatch.py`，每 5 秒记录 `VmRSS/VmHWM/Shmem/SUnreclaim/Unevictable/MemAvailable` 到 `logs/mem.csv` 并留存 `maps.txt`；退出时打印 `VmRSS/Shmem` 峰值与最小可用内存。
- **脚本行号打点**：`026-crash-tracepoint.rb` 用 `TracePoint(:raise)` 记录异常脚本路径/行号（限频 40 条），并自检 `Win32API` 多层 prepend 祖先链顺序。
- **大位图画像（可选）**：`027-bitmap-profile.rb` 在 `POCKETRM_MEM_PROFILE=1` 时统计超过 640×480 的 `Bitmap.new` 分配栈与 Top 10，辅助按 022 模式逐一定位 Panfrost shmem 热点；默认关闭、零开销。
- **回归工具**：新增 `packaging/tools/soak-test.sh`（无人值守多局压测）与 `packaging/tools/qemu-test.py`（同步并运行 QEMU 477 编译、加载仿真、guest 语法/采样器/归因校验与可选压测）。安装包共 26 个有效前置补丁。

## [0.3.2] - 2026-12-30

### RG DS Plus 真机适配定版：1024×768、功能键、RGSS1 兼容与性能/内存修复

- **上屏 1024×768 原生分辨率**：`launch-game.sh` 从 KMS 读取面板原生模式写入 `defScreenW/H`，对大屏 RGSS1 启用 `enableHires=true` + `framebufferScalingFactor=1.6`，以真实 1024×768 帧缓冲等比铺满上屏、无裁切与二次缩放失配；启动前清理抢占上屏的 CananaFileManager `menu.py` / 桥接 / 启动器并通过 `/run/banana/game.pid` 完成 DRM 让屏。
- **掌机功能键补齐**：新增 `bin/gen-keybindings.py` 生成 mkxp-z 原生 `keybindings.mkxp<VER>`，追加 SELECT→Ctrl+Shift、START→F8、F(Guide)→F5，覆盖 `Input::CTRL/SHIFT/F8/F5`；原有 A/B/X/Y/L/R、十字键、L3/R3、R2 4x 与 F+Start 退出保持不变。
- **RGSS1 / Ruby 1.8 全脚本兼容链（012–020）**：新增 9 个字节级保真 `preloadScript` 补丁（裸 `else`→`ensure`、1.8 语法与非法 UTF-8 字节、AST 改写顶层 `@ivar`/`@@cvar`、`Thread.critical=` 垫片、Windows DLL/内存挂钩兼容、缺失 `alias update` 与 `Input.update` 递归、`Object#id` 别名），使《魔力宝贝单机版》477 脚本全量编译 0 失败、加载仿真 0–398 零异常。
- **性能修复（021-gc-tune.rb）**：改写游戏自带 `004:RM内存自动清理脚本`，每秒全量 GC 改为 30 秒增量 GC，消除 MRI Ruby 3.1 GVL 下周期性顿挫；GC 线程 CPU 16% 单核 → 0，会话日志 1415 行 → 152~464 行。
- **创建角色 OOM 闪退修复（022-minimap-memfix.rb）**：替换 `295:小地图★改~~~~~#make_all_map`，直接画到 640×640 目标并跳过被覆盖图块层，去掉 3200×3200 临时位图（约 82MB）与 3 万次双写 blt；真机峰值 shmem 461MB（触发内核 OOM killer）→ 252MB，稳定 193~219MB。
- **启动器与视口细节**：缩小上屏封面下文字号；`002-viewport-dispose.rb` 改为仅 RGSS3 生效，修复《King Exit》中途 `disposed sprite` 闪退且不打断 XP 释放链。
- **Ruby 1.8→3.1 全面兼容审计与补丁链优化（023–024）**：新增 `023-ruby18-object-type.rb` 恢复 `Object#type`→`class`，修复实机行走约 16 分钟后 `272:人物跟随:370` 的 `nil.type` NoMethodError 闪退；新增 `024-ruby18-text-width.rb` 修复 136 脚本 40 处中文文本 `text.size*6` 宽度减半。477 脚本静态审计（语法/API/语义/编码）确认其余兼容点已由 012–022 + 023 完整覆盖；015/016 两次全量 AST 解析合并为单次并加字节预筛、013 加预筛，补丁链启动 971.5ms→601.9ms（-38%），改写结果完全等价。
- 打包脚本 `packaging/build-package.sh` 过滤 `*.bak*` 备份文件，安装包仅包含 23 个有效前置补丁。

## [0.3.1] - 2026-12-28

### 双屏启动器：中英双语、首次选语言、封面与简介库补全

- **首次安装选语言 + 英文界面**：参考 EasyRPG，在 `settings.json` 尚无 `language` 字段时，首次打开启动器弹出双屏语言选择页（中文 / English），选完持久化到 `settings.json` 不再弹；`DEFAULT_SETTINGS` 新增 `language`（默认 `zh`），设置页新增第 1 行「语言 / Language」（共 8 行，行布局与触摸坐标同步重排），支持中英文界面、详情标签、底部键位条与全部状态提示即时切换。
- **触摸映射修复**：底部键位条触摸由中文 label 查表改为按键位常量（`A/Y/X/B/START`）映射，切换英文后触摸不失效；首次语言页支持方向键与触摸选择，B/F 等键在语言页不退出。
- **封面四级兜底链 + 引擎精确识别 + 内置简介库**：
  - 封面：标准标题图提取（`auto-cover.py`）→ 扩展图集 → 自定义兜底 → 第四级运行时标题抓图（新增 `patches/005-title-cover.rb` 在标题画面稳定时自动截图，退出后 `auto-cover.py --compose-snap` 合成 320×448 封面），不覆盖已有正式封面。
  - 引擎：新增 `bin/engine_probe.py`，综合 `Game.ini`、档案头与脚本特征识别 RGSS1/2/3 与非标引擎。
  - 简介：随包附带 `assets/gameinfo.json`（精选中文简介 + 用户自定义覆盖层 `games`）与 `assets/rmdb.json`（1828 款索引大库），四级优先级精确匹配并显示来源标签。
- **启动器交互细节**：L/R 翻页首尾循环相连；F 键在启动器内忽略防误触退出；列表页 B 键 0.6 秒内连按两次退出；修复桥接切换时黑屏与 DRM/KMSDRM 交接返回循环问题。
- 官方打包脚本 `packaging/build-package.sh` 补上 `assets/` 简介库文件拷贝；启动器左上角版本号改为读取包内 `VERSION` 文件。

### 游戏内体验与兼容性修复

- **按住 R2 固定 4x 快进**：新增 `patches/004-r2-fast-forward.rb` 与 `bin/pocketrm-hotkeys.py` 联动，按住 R2 提速到 4x 并在右上角显示 `▶▶ 4x` 角标（`fixedFramerate=0` / `vsync=false` 由启动器写入 `mkxp.json`），松开恢复原帧率，音乐不变调；最终方案为直接按 R2，放弃早期 L2+R2 组合方案。
- **游戏内音量 OSD**：新增 `patches/003-volume-osd.rb`，游戏运行时监听系统 `/run/banana/osd`，按物理音量键在游戏画面上叠出系统风格音量条（2.5 秒隐藏）。
- **热键守护**：新增自研 `bin/pocketrm-hotkeys.py` 替代系统 `gw-hotkeys`，单按 F 或 L2 不再强退游戏（只有 F+Start 同时按住退出且退出码归 0 不弹崩溃提示）；按 `eventN` 数字序枚举并 `select` 同时监听多个 joypad evdev 节点，修复误选 `event10` 漏听手柄。
- **场景与 Win32API 兼容**：新增 `patches/002-viewport-dispose.rb` 清理未释放视口；扩充 `patches/000-win32-stub.rb` 桩并修复 `mkxp.json` 相对路径合并，修复 Fanastasis（user32 假全屏桩）等游戏闪退/启动失败，并为 INI 读写提供纯 Ruby 真实实现（音量键读取默认值返回 100 而非 0），修复 King Exit 启动报错与整局无声问题。
- **启动脚本健壮性**：`launch-game.sh` 在无 `settings.json` 时也默认启用最近邻缩放与存档自动备份；RTP 目录校验 `Graphics` 下非空以跳过空壳目录；启动前清理 `$SAVE/patches/*.rb` 旧残留；中文字体缺失兜底与 `Font/` 单数目录自动挂载；内置运行时含 SDL_ttf 优先选 `(3,1)` Windows Unicode cmap 修复（`0.2.13` 起），修复中文对话标点方块问题。

## [0.3.0] - 2026-12-27

### 双屏启动器：商店磁贴打开游戏墙

- 新增 `bin/pocketrm-picker.py`（纯标准库 + ctypes 调系统 SDL2 / SDL2_image / SDL2_ttf）：
  扫描两张卡的 `roms/rpgss`（压缩包型 + 文件夹型），上屏 **4 列 × 2 行**封面墙（一屏 8 个），
  下屏是选中游戏的详情页——引擎版本 / 卡位 / 体积 / 路径、简介、存档与最近存档时间、
  RTP 就位状态、封面・缓存・字体三项体检、底部按键条。
- **复用系统已有的 DRM 双屏桥接**：选择器把两帧 640×480 RGBA8888 写进
  `/dev/shm/easyrpg-app-top|bottom`（64 字节头，magic `ERPU`），由桥接进程贴上两块 DSI 屏；
  没有重写合成器，也没有自己碰 DRM。启动游戏前先停桥接交出 DRM master，游戏退出后自动重开。
- **入口分工（1A）不变**：系统货架里每个游戏图标仍然直启（`systems.conf` 的
  `run = launch-game.sh %ROM%`）；启动器只从商店磁贴进入，被带游戏路径调用时直接起游戏。
- **游戏运行时下屏黑屏（3A）**：桥接随游戏启动一起退场，mkxp-z 独占上屏。
- **`Game.ini` 标题解码**：掌机 Python 3.14 裁掉了 `_codecs_cn`（没有 `gbk` / `gb18030` /
  `cp932`），改随包分发 `bin/pm_gbk.bin`（21,791 条 GBK 码位，80 KB 压缩表），
  按「严格 UTF-8 → GBK → cp1252」打分挑最像人话的一条，并支持被搬运组二次转码的
  `Ð¡ºìÃ±` 形态回转；顺带清掉「更多资源请访问：seeacg.vip」这类尾巴，统一 `\r` 换行。
- 缓存键与 `launch-game.sh` 对齐（`md5(游戏路径)[:12]`），下屏「缓存」一栏的判断不再错位。

## [0.2.13] - 2026-12-27

### 内置 SDL_ttf 字符映射选择修复：中文标点变方块

- 根因：部分中文改版 RPG 字体（如《Zakuzakuactors.ver1.87》的 `RPG.ttf`）内嵌了
  两个 cmap 子表——Apple Unicode `(0,3)` 只有约 7 千条、缺标点/ASCII/假名，Windows
  Unicode `(3,1)` 约 2.9 万条完整。内置 SDL_ttf 2.0.18 的 `TTF_OpenFontIndexDPIRW`
  在选字符映射时把 `platform_id == 0` 与 `(3,1)` 放在同一个循环里「先到先得」，
  `(0,3)` 子表排在前面就被选中，FreeType 对子表外字符返回 .notdef，导致对话里
  的 `。，、！？「」` 等全部显示成方块（PC 上走 GDI/HarfBuzz 选 (3,1)，所以正常）。
- 修复（`patches/0002-sdl_ttf-prefer-windows-unicode-charmap.patch`）：把选择逻辑拆成
  两轮——先独占查找 `(3,10)` UCS-4，再独占查找 `(3,1)` Windows Unicode BMP，
  仍找不到才走原来的 `(3,0)/(2,1)/(0,*)` 兜底。重编内置 `libSDL2_ttf.a` 并重新链接
  `runtime/mkxp-z`，无需再给单个游戏塞替换字体。

## [0.2.12] - 2026-12-26

### 中文字体修复：Font/ 目录登记 + 缺字兜底

- **`Font/`（单数）目录的字体现在会被引擎登记**：mkxp-z 启动时只扫描「挂载层顶层」
  名称为 `Fonts`（不分大小写）的目录里的 ttf/otf，把字体 family 名（含中文名，例如
  《小红帽之森 1.2》自带 `Font/萝莉体.ttf` 的「萝莉体」）注册进字体表。许多老 RGSS
  工程把字体放在单数 `Font/`，引擎扫不到 → 日志 `Primary font not found: 萝莉体`
  → 退回内置字体，部分汉字渲染成 `□`（标题变「小□帽之森」）。
  `launch-game.sh` 现在在游戏顶层只有 `Font/` 没有 `Fonts/` 时，把其中的 ttf/otf/ttc
  复制到补丁挂载层 `<存档>/patches/Fonts/`（mkxp 一定扫描 patches 层），不改动游戏目录
  （掌机 SD 卡是 exFAT，不能建软/硬链接）。
- **缺中文字体时兜底**：把 BananaOS 自带的 Fusion Pixel 中文像素字体
  （`/usr/share/banana/rnds/fonts/fusion-pixel-12px-proportional-zh_hans.ttf`）也放进
  同一 `Fonts/` 目录，并用 `mkxp.json` 的 `fontSub` 把常见 Windows 中文字体名
  （黑体 / 宋体 / 微软雅黑 / 楷体 / 仿宋 / SimHei / SimSun / MSYH …）映射过去。
  同时修正旧配置里 `fontSub` 写成 `simhei=wqy-microhei`（mkxp-z 的分隔符是 `>`，
  且掌机并没有 wqy-microhei 这个字体族，旧条目实际全部无效）的问题。
- 修掉《黑暗圣剑传说》（blackan）、《小红帽之森 1.2》日志里的
  `Primary font not found: 黑体/宋体/萝莉体`。

## [0.2.11] - 2026-12-26

### RTP 独立资源包 + 双卡 RTP 搜索 + Ruby 1.8 属性兼容

- **RTP 不再进主包，改为单独资源包（需自行下载解压）**：三套官方 RTP 合计约
  250 MB（XP 20.3 MB / VX 39.0 MB / VX Ace 193.2 MB），全部是 PNG/OGG 这类已压缩
  素材，塞进安装包只会让主包从 11.2 MiB 涨到 240 MB+。主包维持原样；Release 另挂三个
  附件 `PocketRM-RTP-XP.zip`、`PocketRM-RTP-VX.zip`、`PocketRM-RTP-VXAce.zip`，
  下载后解压到任意一张卡的 `roms/rpgss/_rtp/{XP,VX,VXAce}/`（README 有目录图与校验点）。
- **`launch-game.sh` 支持「卡上放 zip 自动展开」**：把 `PocketRM-RTP-<ENG>.zip` 放到
  `<卡>/roms/rpgss/`，启动时自动 `unzip` 到同卡 `_rtp/<ENG>/`，并用
  `_rtp/.<ENG>.zip-stamp`（源 zip 的 mtime+size）避免重复解压。文件名须为
  `PocketRM-RTP-XP.zip` / `-VX.zip` / `-VXAce.zip`，zip 顶层即 `<ENG>/Audio|Graphics|Fonts`。
- **双卡 RTP 搜索修复**：旧版 `launch-game.sh` 见到 `/run/sd2/roms/rpgss/_rtp` 存在
  就 `break`，`/data` 上的 RTP 永远进不了 `mkxp.json` 的 `RTP` 数组。现在两张卡上
  实际存在的 `{XP,VX,VXAce}` 子目录全部加入，并在 `launcher.log` 写一行 `RTP: …`。
- **Ruby 1.8 属性名兼容补丁**：新增 `packaging/app/patches/001-ruby18-attrs.rb`，
  把 `attr_accessor :$book1` 之类 `$` 开头的属性名过滤掉（Ruby 1.8 不报错，Ruby 3.1
  抛 `NameError: invalid attribute name '$book1'`）。修复《黑暗圣剑传说》（`blackan`）
  在脚本加载阶段 `002:Game_Temp:58` 的秒退；补丁同样经 `preloadScript` 执行。
- README（中 / 英）、应用内 `README.txt`、`patches/README.txt` 同步更新；
  v0.2.10 的 Win32API 兜底与每局日志、v0.2.9 的商店钩子照常包含。

## [0.2.10] - 2026-12-26

### Win32API 兜底 + 每局可读日志

- 新增前置补丁 `packaging/app/patches/000-win32-stub.rb`：给 `Win32API#initialize`
  包一层 rescue，`kernel32` / `user32` 之类的 Windows DLL 在掌机上加载失败时不再抛
  `RuntimeError`，而是记成哑对象、`call` 一律返回 0。真能加载的库仍走 mkxp-z 原实现。
  修掉的是「日系游戏用 Win32API 做音量/假全屏/Aero 抖动 → 脚本加载阶段崩溃秒退」这一类：
  `King Exit`（`155:音量調整` 要 `kernel32`）、`Fanastasis`（`199:【差替】エセフルスクリーン`
  要 `user32`）。
- 补丁通过 `mkxp.json` 的 `preloadScript` 在游戏脚本之前执行（mkxp-z 的
  `runRMXPScripts()` 里先跑 preloadScript 再执行脚本数组）。`packaging/app/patches/*.rb`
  现在会随包安装、复制到存档目录并自动挂进 `preloadScript`，游戏自带 `mkxp.json` 的
  同名项只能追加在后面。
- `launch-game.sh` 的日志补齐（原来 `log()` 只打 stdout，前端丢掉，崩溃现场无从查）：
  - 每局写 `roms/savestates/rpgss/<游戏>/logs/launcher.log`：启动时间、游戏路径、RGSS
    版本、前置补丁数、生效配置（另存 `mkxp-last.json`）、退出码、运行时长、退出类型；
  - 退出后自动把 `session.log` 尾部 40 行收进 `launcher.log`，一次崩溃现场就够了；
  - `session.log` 不再被 `>` 覆盖，上一份保留为 `session.prev.log`；
  - 另写全局一行摘要 `roms/rpgss/.pocketrm-launch.log`（时间、游戏、rc、时长、类型）。

## [0.2.9] - 2026-12-25

### 商店卸载钩子

- 新增 `packaging/app/store-remove.sh`（随包安装到 `apps/pocketrm/store-remove.sh`），
  供 BananaOS 国区商店目录的 `package.pre_remove` 调用：卸载时移除 `systems.conf` 的
  `[rpgss]` 段与主题图标映射，但不动应用目录本身，由商店随后清掉文件；
  `roms/rpgss` 里的游戏、封面、存档和设置全部保留。
- 商店目录（zjz1012/BananaLinux `china-edition`）的 `package.root` 指向 ZIP 内的
  `apps/pocketrm`，`post_install` 为 `install.sh`，`pre_remove` 为 `store-remove.sh`。

## [0.2.8] - 2026-12-25

### 更换系统货架图标

- `porting/images/PocketRM.png` 换成新的 640×480 像素海报图标（PocketRM 字标 + 红宝石与剑 +
  白色对话框 + 披风小骑士）。
- `build-package.sh` 照旧把这张图同步到 `assets/icon.png`（系统货架主题 `icons.rpgss` 指向它）、
  `images/icon.png`（商店目录卡片图）以及 `tiles/media/box|label/PocketRM.png`（商店磁贴）。

## [0.2.7] - 2026-12-25

### 自动封面改为从游戏包内解出标题画面

- 删除「缺封面时画深蓝渐变 + 游戏名文字占位卡」的做法（`SDL2_ttf` 文字渲染代码一并移除）。
- `bin/auto-cover.py` 现在会读游戏 `Data/System.rvdata2`（XP 为 `Data/System.rxdata` / `System.rvdata`）
  里的 `@title1_name` / `@title_name`，到 `Graphics/Titles1`（VX/VX Ace）或 `Graphics/Titles`（XP）
  找标题图；标题图可以在游戏目录 / zip 的散装文件里，也可以在 `Game.rgss3a` / `Game.rgss2a` /
  `Game.rgssad` 加密档案里（内置只读解析 + 解密）。有 `@title2_name`（`Titles2` 前景图）时按
  同一比例叠在中央；XP 自定义标题画面（`Graphics/Pictures/Title-BG*.png`）作为兜底。
- 封面输出仍是 320×448：标题画面等比缩放居中，上下空白用同一张图放大模糊压暗铺底；
  用系统 `SDL2_image` 解码、`SDL2` 缩放，纯标准库 + ctypes，无 pip 依赖。
- 找不到标题图的游戏不再生成封面（不写文字卡），其余逻辑（幂等跳过已有封面、`--force`、
  `--dry-run`、`.rgssdir` 占位文件、`changed` 回调不写探测文件）保持不变。

## [0.2.6] - 2026-12-25

### 修复：带 Game.rgss3a 档案的游戏散装脚本补丁不生效（Asanuma 闪退）

- mkxp-z 的 FileSystem 挂载顺序是 patches → 游戏档案 → 游戏目录；游戏目录里同时有 `Game.rgss3a`
  和散的 `Data/Scripts.rvdata2` 时，档案里的旧脚本会盖住散文件。Asanuma 的兼容补丁就是散文件形式，
  于是仍加载了原版 `画面サイズ`（Ruby 3 下 `class << Graphics` 里的类变量直接报错退出）。
- `launch-game.sh` 检测到「有档案 + 存在散 Data/Scripts.rvdata2」时，把 `$GAME_DIR` 放进
  mkxp.json 的 `patches` 最前面（随后才是 `$SAVE/patches`），散文件覆盖档案同名文件、档案其余
  文件照常读取；游戏自带 mkxp.json 的 `patches` 只能追加在后面。
- 另外：Asanuma 的 `RGSS_SteamUserStatsLite`（Win32API 加载 steam_api.dll）在掌机上不存在 Steam，
  已改为无操作桩（脚本 161），连同已有补丁一起写回 `Asanuma.zip` 的 `Data/Scripts.rvdata2`
  （原压缩包备份在 `/data/roms/Asanuma.zip.orig-backup`）。

## [0.2.5] - 2026-12-25

### F + Start 强制退出

`launch-game.sh` 改为后台启动引擎，并调用系统自带的 `/usr/libexec/banana/gw-hotkeys <PID>`
（Game&Watch 同款热键监听，反汇编确认其监听 `retrogame_joypad` 的 0x13c(F/guide)+0x13b(Start)
并给进程发 SIGTERM）：
- 按住 **F + Start** → 引擎被 SIGTERM 结束，回到货架；退出码 143 不写崩溃提示
- 菜单关闭游戏（TERM 到启动脚本）时，脚本把 TERM 转给引擎（与 `run-gw` 同款做法）

提示：游戏运行中不要用 unzip 直接覆盖 `launch-game.sh`（bash 按偏移续读旧文件会读错位），
装机时先解到临时目录再 `mv` 替换。

## [0.2.4] - 2026-12-25

### 手柄按键重排：对齐 EasyRPG

真机实测 `retrogame_joypad` 走的是系统 SDL 内置库的映射（`a:b0,b:b1,x:b2,y:b3`），
而 mkxp-z 按 SDL 逻辑键转换（SDL A→RGSS C 确定、B→RGSS B 取消、X→RGSS A 冲刺、Y→RGSS X），
结果物理键是反的：A(右)=取消、B(下)=确定、X(上)=冲刺、Y(左)=X 键。

`launch-game.sh` 现在在启动引擎前导出 `SDL_GAMECONTROLLERCONFIG`（覆盖本机 GUID 和
`run-gw`/`run-pokedaisy` 的同型号 GUID；mkxp-z 内置 gamecontrollerdb 不含该手柄，不会覆盖），
布局与同机 EasyRPG 一致：

| 物理键 | 作用 |
| --- | --- |
| A（右） | 确定 |
| B（下） | 取消 / 打开菜单 |
| Y（左） | 冲刺（Shift） |
| X（上） | 附加键（RGSS X） |
| 十字键 | 方向 |
| L / R | 翻页 |

注：mkxp-z 不绑定 Start/Select，EasyRPG 里 Start=确定 这类行为暂无法直接映射。

## [0.2.3] - 2026-12-25

### 新功能：文件夹游戏直接上货架（`.rgssdir` 占位条目）

真机确认：货架只列扩展名匹配 `ext` 的**文件**，不列文件夹。按以前「把游戏文件夹直接放进
`roms/rpgss/`」的说明操作，游戏（如 `King of Light`、`光明王传说`，RPG Maker XP 原样文件夹）
不会出现。

- `[rpgss]` 的 `ext` 增加 `rgssdir`。`auto-cover.py`（同时是系统段 `changed` 回调）扫描时，
  为每个游戏文件夹在 `roms/rpgss/` 根目录生成 `<文件夹名>.rgssdir` 占位文件，内容第一行是
  该文件夹相对 `roms/rpgss/` 的路径（支持分类子目录）。文件夹改名/压缩都不用做，不占额外空间。
- `launch-game.sh` 收到 `.rgssdir` 时读第一行，切回真正的文件夹走原有启动链路（版本识别、
  RTP、mkxp.json、存档）。
- 存档 / 数据 ID 保留中文：`光明王传说` 不再被清洗成 `______` 与其它中文游戏撞目录；
  空格等符号换成 `_`（`King of Light` → `King_of_Light`）。
- 安装目录的 `README.txt` 更新说明；删游戏时把同名 `.rgssdir` 一起删掉即可。
- 沙箱验证：文件夹游戏自动生成占位 → 按占位启动识别为 RGSS1、配置写 `runtime/mkxp.json`、
  存档落 `savestates/rpgss/King_of_Light` 与 `savestates/rpgss/光明王传说`。

## [0.2.2] - 2026-12-25

### 修复：真机从货架启动后 13 秒退出（引擎读不到配置）

真机首次启动日志显示 `Could not read Game.ini` → `RGSS version 1 (RPG Maker XP)` → 立即 `Shutting down`。
对照 mkxp-z 源码（`src/main.cpp`、`src/config.cpp`）：启动时先 `chdir(SDL_GetBasePath())`
（即 `runtime/` 目录），再从当前目录读 `mkxp.json`，之后才 `chdir(gameFolder)` 读 `Game.ini`。
`launch-game.sh` 把配置写在存档目录的 `run/mkxp.json`，引擎根本没看见，用的是默认值
（`rgssVersion=0`、`gameFolder=""`）。

- 启动前把 `$RUN/mkxp.json` 复制到 `$APP/runtime/mkxp.json`（引擎实际读取位置）。
- 存档 / 数据 ID 改为取**压缩包名**（`Asanuma.zip` → `Asanuma`），不再用解包缓存目录的 md5 键
  `97cdfbb86f64`；zip 游戏存档落回 `/run/sd2/roms/savestates/rpgss/Asanuma`。
- `HOME` 固定到 `$SAVE/home`：`banana-ui` 传下来的 `HOME` 是 `/`，引擎缓存写 `//.cache` 报只读。
- 桩运行时验证：配置落到 `runtime/mkxp.json`、`rgssVersion=3`、`dataPathApp=Asanuma`、`HOME` 在存档目录内。

## [0.2.1] - 2026-12-25

### 修复：`changed = auto-cover.py` 触发菜单无限重扫

- `auto-cover.py` 之前每次运行都在 `roms/rpgss/media/box/` 写一个 `.write-test` 探测可写性。
  该脚本同时是系统段的 `changed` 回调，而菜单监视整个系统目录：写入 → `games folder changed`
  → 菜单重扫 → 再调 `changed` → 再写 `.write-test`，`banana-ui.log` 里形成每秒数次的死循环，
  货架还会被反复重建。
- 改为**不写任何探测文件**：只在确实要生成 PNG 时直接写目标文件，失败（卡片只读）再回落
  `/data/roms/rpgss/media/box/`。已有封面时直接跳过，一次扫描后循环自然停止。

## [0.2.0] - 2026-12-25

### 形态调整：Ports 端口 → 原生系统货架

参考同作者 [easyrpg-banana](https://github.com/xboo1985/easyrpg-banana) 的商店应用形态，
把 PocketRM 从「Ports 单入口 + 脚本内选游戏」改造为 BananaOS 原生货架直出：

- **商店应用布局**：`/data/store/apps/pocketrm/`（运行时、启动/安装/卸载脚本、bin 辅助工具、补丁）
  + `/data/store/tiles/PocketRM.sh` 磁贴与磁贴封面；不再在 `roms/ports/` 放置快捷方式。
- **系统注册**：`/data/banana/systems.conf` 新增 `[rpgss]` 段（name/maker/folder/ext/run/perf/
  always/display/changed/covers），游戏直接出现在主菜单「RPG Maker」行，选中即运行。
- **货架入口链路**：`launch-game.sh %ROM%` 接收货架传入的游戏路径；zip 解包到可写缓存，
  识别 RGSS 版本，生成 `mkxp.json`，落到跟随游戏所在卡的存档目录后启动引擎。
- **自动封面**：`bin/auto-cover.py` 在进菜单、游戏增删后后台为缺封面游戏生成
  `roms/rpgss/media/box/<stem>.png`（纯 SDL2_ttf 文字兜底卡片，无 pip 依赖）。
- **幂等安装/卸载**：`install.sh` 备份并合并系统段、注册主题图标、创建 RTP 目录；
  `uninstall.sh` 反向清理并保留游戏、封面、缓存与存档。
- **辅助脚本**：`merge-systems.py`（系统段安全合并/移除）、`shelf-icon.py`（主题图标映射与还原）、
  `unpack-game.py`（zip 嵌套目录定位与平铺解包）。

### 与 v0.1.1 的关系

- 引擎二进制与私有库不变，直接复用 v0.1.1 构建产物；适配层代码迁移到 `packaging/`。
- 旧 `porting/` Ports 文件保留为历史参考，不再随 v0.2 包发布；安装时清理 v0.1.1 遗留端口快捷方式。

### 掌机验证记录（RG DS Plus / BananaOS 0.8.1）

已在掌机完成注册层与启动前链路的实测：

- `install.sh` 幂等写入 `[rpgss]` 段、合并到 `/run/banana/systems.conf`，`ocean` 主题写入
  `icons.rpgss`；v0.1.1 遗留的 `roms/ports/PocketRM.sh` 已清理；两卡 `_rtp/{XP,VX,VXAce}` 已创建。
- `auto-cover.py` 在真机生成 `roms/rpgss/media/box/Asanuma.png`（320×448 文字卡片）。
  过程中修掉三处 bug：`TTF_SizeUTF8` / `TTF_RenderUTF8_Blended` / `SDL_ConvertSurfaceFormat`
  未声明指针参数类型（64 位下被截断成 `c_int` → 段错误）；`write_png` 行切片写错
  （`(y+1)*3` → `(y+1)*W*3`，PNG 只剩 74 字节）。
- `launch-game.sh` 用桩 runtime 走通两条链路（不直启引擎，遵守 DRM master 红线）：
  文件夹游戏识别为 RGSS3、存档落到 `savestates/rpgss/Asanuma/`、游戏自带 `mkxp.json` 合并生效；
  zip 游戏按最浅标志文件平铺解包到 `.pocketrm-cache/<md5 12位>/`，缓存目录就绪后启动。
  修掉存档目录名尾随下划线（`basename` 带换行被 `tr -c` 替换）与 zip 游戏存档落点未跟随源卡两处。
- 待真机人工确认（必须从菜单进入）：货架是否列出游戏、选中后引擎拿 DRM master 出画面。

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
