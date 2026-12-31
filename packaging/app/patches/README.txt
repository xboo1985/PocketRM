把 *.rb 放这里：启动游戏时会被复制到存档目录的 patches/，并写进 mkxp.json 的
preloadScript，在游戏脚本之前执行（用来做引擎级兜底）：

- 000-win32-stub.rb（含窗口矩形/桌面区域 API 非零成功兜底，修 Fanastasis 全屏脚本 nil.width）    把加载不到的 Win32API 库（kernel32 / user32 ...）变成空操作；
                       其中 GetPrivateProfileInt / WritePrivateProfileString 走纯 Ruby
                       INI 读写（键缺失返回传入默认值、写入返回 1，文件存于本游戏存档目录
                       POCKETRM_SAVE_DIR 下），避免音量类设置读到 0 导致整局无声。
- 001-ruby18-attrs.rb  容忍 Ruby 1.8 时代的 attr_accessor :$name 写法（Ruby 3.1 会抛
                       NameError: invalid attribute name），忽略 "$" 开头的属性名。
- 002-viewport-dispose.rb 释放 Viewport 时把仍挂在其上的未释放 Sprite 用 viewport=nil
                       安全脱离并隐藏（不 dispose 对象），避免孤儿 Sprite 在 mkxp-z
                       prepareDraw 阶段访问已释放 Viewport 抛 RGSSError: disposed viewport，
                       同时避免提前 dispose 导致游戏后续 dispose 链抛 disposed sprite
                       （如 King Exit 145:XPスタイルリフォーム:798 战斗结束中途闪退）。
                       v3 起仅在 RGSS3（POCKETRM_RGSS_VER=3，由 launch-game.sh 导出）生效；
                       RGSS1 下 mkxp-z 本会自动释放挂载 Sprite，脱离反而打断 XP 释放链。
- 003-volume-osd.rb     游戏内音量 OSD：监听系统音量守护写入的 /run/banana/osd，音量变化时
                       在游戏画面顶部弹出蓝色喇叭音量条 2.5 秒（不抢按键、不改音量；可用
                       环境变量 POCKETRM_VOLUME_OSD=0 关闭）。
- 004-r2-fast-forward.rb R2 快进：配合 bin/pocketrm-hotkeys.py（单独按住 R2 时把倍率
                       4 写入状态文件 /tmp/pocketrm-ff，松开 R2 即写回 1），在加速时
                       提高 Graphics.frame_rate 并临时开启 Graphics.frameskip，
                       右上角显示 ▶▶ 4x 角标，松开恢复原速；BGM 音高速度不变。
                       依赖 mkxp.json 的 fixedFramerate=0、vsync=false（launch-game.sh 已配好）。
                       可用环境变量 POCKETRM_FF=0 关闭。
- 005-title-cover.rb   缺封面时的实机标题抓拍兜底（仅当 launch-game.sh 传入非空
                       POCKETRM_COVER_SNAP 时启用）：从启动 9 秒后每 3.5 秒采样，
                       找到亮度正常且画面稳定的标题画面时把原图写到 POCKETRM_COVER_SNAP；
                       游戏退出后由 launch-game.sh 调 auto-cover.py --compose-snap
                       合成标准 320x448 封面。已有封面时该环境变量为空，补丁零开销不启用。

- 007-trgssx-text.rb   游戏用 KGC::BitmapExtension / TRGSSX.dll 接管 draw_text 时
                       （mkxp-z 下 DLL 被桩成空操作，对话框有框无字、字宽为 0），
                       在首次 Input.update 把 draw_text/text_size 还原为游戏保留的
                       原生 _draw_text/_text_size，字体继续走 fontSub。

注意 patches/ 同时是 mkxp-z 的虚拟文件系统覆盖层，所以这里的 .rb 会先于游戏目录被
搜索；不要用和游戏文件同名的文件名。
008-rgd-config-compat.rb  RGD 播放器专有方法兼容（Graphics#vsync、Font#default_pixel/#pixel、Input 按键映射读写/名称、字体家族名映射、保持掌机全屏、存档截图 Bitmap Marshal 序列化），修复 Deteriorate1（化鬼）启动 NoMethodError
009-font-auto-map.rb  通用自带字体别名自动解析（扫描 Fonts/*.ttf、*.otf 的 name 表，仅在引擎找不到原字体名时把文件名/中文名/全名映射到已登记的家族名，支持 Font.default_name、Font#name、Font.new、Font.exist?）
010-text-color-white.rb  Eagle 消息脚本文字颜色统一为不透明白色（仅覆盖 MESSAGE_EX.text_color，避免自定义皮肤调色板像素透明/过暗导致对话关键字和选项文字隐形）
- 015-rgss1-nil-self.rb  RGSS1(XP) 顶层 self=nil 兼容：mkxp-z 为还原 XP 语义把 topSelf 设为 nil，MRI Ruby 3.x 的 nil 已冻结，游戏顶层 @ivar 读写会抛 FrozenError / NoMethodError（魔力宝贝 004:RM内存自动清理脚本:19、280:自动战斗1:96 `for i in @skill_set_1`）；仅在 POCKETRM_RGSS1_NIL_SELF=1（launch-game.sh 对 RGSS1 设置）时，用 MRI 内置 RubyVM::AbstractSyntaxTree（掌机 mkxp-z 无 Ripper#lex）精确定位 class/module/def/sclass 之外的 :IVAR/:IASGN 节点，把 $RGSS_SCRIPTS 中所有顶层 @ivar 改写成 $pocketrm_top_<name>，类/方法体内、字符串与注释一律不动；按 ASCII-8BIT 处理 GBK/Shift_JIS 字节逐字节不变。排在所有语法/编码补丁之后（015）执行，确保 AST 能解析全部脚本。
- 012-ruby18-bare-else.rb Ruby 1.8 裸 else（无 rescue 的 begin/else）兼容：MRI Ruby 3.x 报 SyntaxError "else without rescue is useless"（魔力宝贝 131:物品完美美化版:107/304 与 132:物品完美美化版1:261）；仅把匹配到确切上下文的裸 else 改为 ensure，块嵌套与运行顺序保持不变，按 ASCII-8BIT 保留原字节。
- 013-ruby18-syntax.rb  Ruby 1.8 遗留语法兼容：缩进的 =end 块注释结束符归零到行首；反斜杠+CRLF 续行与方法括号参数合并（激活码类脚本 File.open\ + ("注册码.txt","r")）；去掉 ".method (a, b)" 方法名与左括号间空格（AVI播放器 $MP_keybd.call (...)）；去掉 "when expr:" 行尾冒号（特技效果）。按 ASCII-8BIT 处理，GBK/Shift_JIS 字节逐字节不变。
- 014-invalid-utf8-sequence.rb 非法 UTF-8 字节序列兼容：mkxp-z 把默认内外部编码设为 UTF-8 并给脚本打 UTF-8 标签，Ruby 3.x 对 UTF-8 编码的代理区字节（ED A0 B5 ...）报 SyntaxError "invalid multibyte char (UTF-8)"（魔力宝贝 229:星球大战:58 致谢文本）；仅把合法脚本跳过，对非法序列逐段替换为 U+FFFD 并恢复原编码标签，其余字节原样保留。
- 016-ruby18-toplevel-cvar.rb Ruby 1.8 顶层 singleton class 类变量兼容：Ruby 1.8 允许顶层 `class << Graphics` 中使用 `@@gif_sprites`（魔力宝贝 319:GIFSprite:613/631/637/644/652），MRI Ruby 3.x 报 RuntimeError "class variable access from toplevel"；用内置 AST 只改写顶层 :SCLASS（不在 class/module/def 内）子树中的 :CVAR/:CVASGN 为 `$pocketrm_cvar_<name>`，正常类/模块中的类变量不动，ASCII-8BIT 保留 GBK 字节。
- 017-ruby18-thread-critical.rb Ruby 1.8 Thread.critical 兼容：MRI Ruby 1.9+ 移除了 Thread.critical / Thread.critical=（由 GVL 统一调度），魔力宝贝 319:GIFSprite:621/623 的 `Graphics.update_critical` 仍会调用；仅在缺失时给 Thread 单例安装空操作垫片，其它线程行为不变。
- 018-windows-dll-compat.rb Windows 专用 DLL/内存挂钩兼容：魔力宝贝 385:Base / 424:Base（Fux2::Win32Tools）在 init 里查 `GetModuleHandle("RGSS103J.dll")`，Linux mkxp-z 下 000 桩返回 0 触发 `raise 'wrong dll file'` 阻断加载；386:Sushi / 425:Sushi 随后按该基址注入机器码。本补丁仅对已 stub 的 Win32API 让 GetModuleHandle/GetProcAddress/VirtualProtect/WriteProcessMemory/GetSystemMetrics/OnFocus 返回安全非零占位值（内存写入仍是空操作，OnFocus 返回 1 避免 325:_Start 屏蔽全部按键），并停用 405:对话导出工具顶层 `dialog.export_all_dialogs` 与 `exit`（否则游戏加载完立即退出）。
- 019-alias-update-compat.rb RGSS1 缺失 alias 目标与 Input.update 递归兼容：魔力宝贝 289:----打卡窗体---- 的 `Scene_Rwch` 与 390/403/406/410:完整鼠标系统的 `Window_Selectable_gm` 在 RGSS1(XP) 下无 `update` 方法，alias 抛 NameError；在对应 alias 前插入空 `update` 定义。同时 007-trgssx-text.rb 对 Input.update 的 prepend 钩子与游戏脚本 `alias`/`method(:update)` 包装形成自递归（SystemStackError）；把该钩子改为首次恢复 Bitmap 文本后直接调用捕获时的原始 update 方法，不再 `super` 回后续包装（对所有游戏生效，行为等价）。
- 020-ruby18-object-id.rb Ruby 1.8 Object#id 兼容：MRI Ruby 1.9+ 移除了 Object#id（旧版等价于 object_id，nil.id 为 4）；魔力宝贝 272:人物跟随:124 在队伍未满 5 人时对空位 nil 调用 `actor.id <= 30`，进新游戏时抛 NoMethodError。仅在宿主缺少 :id 时给 Object 安装 `alias id object_id`，自定义 id 方法（Game_Actor 等）不受影响。
- 021-gc-tune.rb 魔力宝贝性能修复（抑制高频全量 GC）：脚本 004:RM内存自动清理脚本（Scripts.rxdata 第 4/447 项，第 414 项为 =begin 注释副本）默认 GC_FREQ=1 启动后台线程每秒执行一次全量 GC.start，并在 Graphics.transition/freeze 叠加 GC.start；在 MRI Ruby 3.1 GVL 下每次全量 GC 独占逻辑线程约 100~160ms，实测 GC 线程占 16% 单核 CPU，导致周期性顿挫与整体运行缓慢。本补丁仅改写这两处有效脚本（跳过注释副本）：GC_FREQ 1→30、GC_TRANSITION true→false、GC.start→GC.start(full_mark: false, immediate_sweep: false) 增量 GC，平滑帧时间。按字节替换保留原编码，477 脚本全量编译 0 失败。
- 上屏 1024x768 原生分辨率定版（引擎配置，无需 Ruby 补丁）：launch-game.sh 从 KMS 读面板原生模式写入 mkxp.json 的 defScreenW/defScreenH（1024x768），并对 RGSS1 启用 enableHires=true + framebufferScalingFactor=SCREEN_W/640（1.6）。引擎以真实 1024x768 帧缓冲渲染，把脚本的 640x480 逻辑坐标等比放大 1.6 倍铺满整块上屏，画面完整、无裁切、无黑横条纹与二次缩放失配；游戏自带 mkxp.json 不得覆盖这几项。注意不能只设 defScreenW/H 而关闭 enableHires：那样帧缓冲仍为 640x480，游戏中按 1024x768 布置的标题/立绘会被放大裁切（真机抓帧证实）。enableHires 在缺少 Hires/ 高清素材时会产生 No high-res / GAME BUG: setPixel 等告警日志与额外绘图开销，主性能瓶颈已由 021-gc-tune.rb 消除每秒全量 GC 解决。
- 023-ruby18-object-type.rb Ruby 1.8 Object#type 兼容：MRI Ruby 1.9+ 移除了 Object#type（旧版等价于 Object#class，nil.type 返回 NilClass）；魔力宝贝 272:人物跟随:370 的 `case @move_list[i].type` 在 @characters[i] 存在而对应 @move_list[i] 为 nil 时（实机行走约 16 分钟后出现）抛 NoMethodError "undefined method `type' for nil:NilClass" 导致退出码 1 闪退。仅在宿主缺少 :type 时给 Object 安装 `alias type class`；自定义 type / type=（RPG::Weather 等）不受影响。全游戏 477 脚本共 13 处 .type 调用已逐一审查，恢复后与原版 Ruby 1.8 语义等价，477 脚本全量编译 0 失败。
- 024-ruby18-text-width.rb Ruby 1.8 String#size 字节宽度兼容：Ruby 1.8 按字节计 String#size（GBK 汉字 2 单位），MRI 3.x UTF-8 按字符计（汉字 1 单位）；全量审计 477 脚本共 40 处 `text.size*6` 绘制宽度计算，全部位于 136:Window_Help乔西 的中文道具/技能帮助行（"价格："、"范围："、"消耗SP："、"命中率："），字符计数使中文宽度减半导致文字重叠/截断。按字节精确替换为 `(text.gsub(/[^\x00-\x7f]/, '  ').size*6)`，非 ASCII 字符按 2 个半宽单位计，恢复 1.8 布局；477 脚本编译 0 失败。
- 025-virtual-mouse.rb 摇杆虚拟鼠标 → Win32API 鼠标桥接（魔力宝贝鼠标修复）：魔力宝贝 390/403/406/410 的 66RPG「完整鼠标系统」全部经 user32 的 GetCursorPos / ScreenToClient / GetKeyState / ShowCursor 取坐标和按键，掌机无 user32 时 000 桩一律返回 0，鼠标精灵恒在 (0,0) 且左右键永不成立。bin/pocketrm-hotkeys.py 读 RG DS Plus 唯一物理摇杆 ABS_X/ABS_Y（±1800；ABS_RX/ABS_RY 是未焊接空 ADC 通道，绝不读取），加死区 220 与 1.4 次幂曲线按 360px/s 积分到 640×480 逻辑坐标，与按下摇杆（L3/R3 任一 = 左键）/L2（右键）一起原子写到 $POCKETRM_VMOUSE_STATE（"enabled x y buttons\n"）；本补丁在游戏脚本前 prepend Win32API.new，把 GetCursorPos 写入 pack('ll') 缓冲、ScreenToClient 返回 1、GetKeyState(0x01/0x02) 按下返回 -128（满足 Mouse.update 的 left_down[7]==1）、GetAsyncKeyState 按下返回 -32767（满足全键盘脚本的 & 0x01==1），其余 Win32API 与未启用时不改动。按键：摇杆=移动光标，按下摇杆（L3/R3 任一，适配单摇杆机型）=左键，L2=右键，SELECT+L=开关虚拟鼠标（默认开；关闭后摇杆恢复方向键，不额外起进程、不 grab 手柄、不依赖 uinput）。
- 026-crash-tracepoint.rb P0 崩溃归因（异常脚本行号打点 + 补丁顺序自检）：用 TracePoint(:raise) 在异常发生时把 path:lineno 与异常类/消息原子写到 $POCKETRM_TRACE_FILE（默认 $SAVE/logs/last-line.txt），同 0.2 秒限频、最多 40 条、不吞异常，可用 POCKETRM_TRACE_LINES=0 关闭；TracePoint 对象由 $POCKETRM_TRACE_POINT 全局持有防止被 GC 静默 disable。同时在所有补丁加载完后检查 Win32API.singleton_class.ancestors 是否含 PocketRMWin32NewHook(000) 与 PocketRMVirtualMouse(025)，防止多层 prepend 顺序被改乱导致鼠标/INI 兜底静默失效。
- 027-bitmap-profile.rb P1 大位图内存画像（可选，默认零开销）：仅当 POCKETRM_MEM_PROFILE=1 时 prepend Bitmap#initialize，记录面积 > 640×480 或单边 > 1024 的分配（尺寸、面积、脚本编号/标题/行号）到 $POCKETRM_BITMAP_PROFILE（默认 $SAVE/logs/bitmap-profile.csv），at_exit 打印面积 Top 10，用于按 022 模式逐一定位 Panfrost shmem 热点。
- 028-autoshot.rb 无人值守自动测试的画面取证（诊断专用，默认零开销）：仅当存档 logs 目录存在 .autoshot 标记（packaging/tools/auto-test.py 写入并清理）时启用；每 600 帧（约 10 秒，上限 20 张）用 Graphics.snap_to_bitmap + get_pixel + Zlib 纯 Ruby 写 PNG 到 $SAVE/logs/shot-XXX.png，供 PC 端自动测试器拉回核对画面/字体/分辨率（设备无 /dev/fb0、DRM master 又被引擎持有，fb 抓帧不可行时的唯一画面取证手段）。启停原因写入 logs/.autoshot-diag。普通游玩无标记，整段补丁除一次 File.exist? 外零开销。
- P0/P1 启动器与工具（无需 Ruby 补丁）：bin/pocketrm-memwatch.py 每 5 秒采样 VmRSS/VmHWM/Shmem/SUnreclaim/Unevictable/MemAvailable 到 $SAVE/logs/mem.csv 并留存 maps.txt；launch-game.sh 退出时按退出码精确分类（1=Ruby/显示、137 结合 dmesg Killed process <GPID> 区分内核 OOM 与菜单收尾、139=SIGSEGV、138/140=USR1/USR2 误发），附最后异常位置与内存峰值摘要，异常退出均写 game_crash 状态；packaging/tools/soak-test.sh 无人值守多局压测（在掌机/QEMU 本机跑），packaging/tools/auto-test.py PC 端掌机全自动测试器（SSH 触发 /run/banana/launch → 内存/日志监控 → evdev 注入 F+Start 干净退出 → 拉回 028 截图与指标），packaging/tools/qemu-test.py 一键同步并在 QEMU 回归（477 编译 + 加载仿真 + guest 语法/归因/压测）。
- Ruby 1.8→MRI 3.1 全面兼容审计与补丁链优化（packaging/tools/audit-ruby18*.py）：对 Scripts.rxdata 全部 477 脚本（128636 行 / 4.32 MB，476 UTF-8 + 1 含非法 UTF-16 代理字节，375 CRLF）做语法/API/语义/编码四类静态扫描与逐点复核。结论：真实移除 API 仅 Object#id、Object#type、Thread.critical= 与非法 UTF-8 字节（012–014、017、020、023 已完整覆盖）；String#each / String#to_a / Array#choice / Hash#index / Object#taint / File.exists? / URI.escape / .methods 字符串返回值 / const_defined? 继承差异 / Symbol#to_s 冻结修改 / 块变量遮蔽等均为 0 处命中；sort 27 处、eval 12 处、Marshal 133 处与 pack/unpack 95 处与 MRI 3.1 兼容。唯一残留语义差异为 40 处中文文本字节宽度（024 修复）。启动性能：015 与 016 原先各对 477 脚本全量 AST.parse（合计 858 ms，占整条补丁链 88%，却只改动 4 个脚本）；现将两次 AST 遍历合并为 015 单次遍历并加字节预筛（@ / @@+class），016 在 $POCKETRM_AST_CVAR_DONE 时直接跳过、单独运行也保留预筛，013 增加 4 项 include? 预筛。实测补丁链 971.5 ms → 601.9 ms（-38%），改写统计完全等价（60 ivar/3 脚本、4 cvar/1 脚本、56 行/22 脚本、4 行/3 脚本），477 脚本全量编译 0 失败，离线全量加载仿真 0–398 号零异常。
另外 launch-game.sh 在启动引擎前会停止抢占上屏的 CananaFileManager menu.py / 桥接等进程，并向 banana-ui 声明本游戏 PID（/run/banana/game.pid，banana-ui 借此判断游戏是否在跑）。注意：DRM master 只在 banana-ui 自己发起启动时让出（约 700ms），外部 SSH 直调启动器会因 banana-ui 持有 master 报 kmsdrm not available——外部启动请把游戏路径写入 /run/banana/launch，由菜单按货架同款流程启动（main.cpp:4297 官方 SSH 测试入口）。
与 012–023 配合后魔力宝贝 477 个脚本在真机等价 UTF-8 模式下全量编译 0 失败（compat-check.rb），离线全量加载仿真 0–398 号脚本 0 异常并进入 399:Main 主循环（compat-sim/simulate.rb）。
- 掌机功能键补齐（引擎原生键位表，无需 Ruby 补丁）：mkxp-z 默认手柄绑定只覆盖方向/A/B/X/Y/L/R，不含 Ctrl/Shift/F5..F9，而魔力宝贝脚本用到 Input::CTRL（292/401 对话高速跳过）、Input::SHIFT（380 商店 SHIFT+确定成交）、Input::F8（260 自动存档、437 设置菜单）、Input::F5（091/105 截图）。bin/gen-keybindings.py 在每次启动时生成 $SAVE/data/PocketRM/$ID/keybindings.mkxp<VER>（引擎 customDataPath 读取），保留全部默认绑定并追加 SELECT→Ctrl+Shift、START→F8、F(Guide)→F5；物理 A=确定(C)、B=取消(B)、X=地图/冲刺(A)、Y=附加(X)、L/R=翻页、十字键/左摇杆=方向、L3/R3=Y/Z 均不变，R2 4x 快进与 F+Start 退出仍由 pocketrm-hotkeys.py 处理。RG DS Plus 实机 evdev→SDL→RGSS 全链路注入验证通过。
- 022-minimap-memfix.rb 创建角色确认后进入地图 OOM 闪退修复：295:小地图★改~~~~~ 的 make_all_map 原先先创建整张地图 32 倍尺寸的临时位图（地图 903 为 100x100 格 → 3200x3200，enableHires 下含孪生位图约 82MB），逐格 3 层 blt（30000 次、hires 双写 60000 次 GL draw），再 stretch_blt 缩小到 640x640；Panfrost 驱动瞬态 GEM BO 回收跟不上分配，shmem 从 95MB 冲到 461MB 触发内核 OOM killer 杀掉 mkxp-z（dmesg: rgss invoked oom-killer / Out of memory: Killed process mkxp-z）。本补丁按字节精确替换该方法：直接创建缩小后的目标位图，逐格 stretch_blt 到对应 6x6/7x7 小格，并从 z=2 向下遍历遇到首个有效图块即 break（跳过被覆盖底层）。视觉等价，临时纹理 82MB→约 3MB；实机创建角色并进入地图 903 峰值 shmem 461MB→252MB，稳定在 193~219MB，可用内存 302MB，无任何脚本异常，1024x768 画面不变。
