## PocketRM v0.3.2 — RG DS Plus 真机适配定版（1024×768 / 功能键 / RGSS1 全脚本兼容 / 性能与内存修复）

适用设备：**Anbernic RG DS / RG DS Plus（BananaOS 0.8.1，aarch64）**。引擎仍为 mkxp-z 2.4.2（GLES 后端、内置 Ruby 3.1.3、ALSA 音频），本版不改运行时二进制，只更新启动器、补丁链与键位表。

### 安装与升级

1. 下载 `PocketRM-v0.3.2-BananaOS-aarch64.zip` 与同目录 `PocketRM-v0.3.2-SHA256SUMS.txt`（用 `sha256sum -c` 校验）。
2. 直接解压到卡 1 的 **`/data/store`**（ZIP 顶层就是 `apps/`、`tiles/`，不要多套一层目录）。
3. 手动解压后执行一次 `sh /data/store/install.sh` 补齐权限并注册。已有旧版可直接幂等覆盖，游戏、存档、封面全部保留。

### v0.3.2 重点修改

- **上屏 1024×768 原生分辨率定版**
  - `launch-game.sh` 从 `/sys/class/drm/card0-DSI-2/modes` 读面板原生模式（1024×768）写入 `mkxp.json` 的 `defScreenW/H`；RGSS1 且面板大于 640×480 时启用 `enableHires=true` + `framebufferScalingFactor=1.6`。
  - 引擎以真实 1024×768 帧缓冲渲染，把脚本的 640×480 逻辑坐标等比放大铺满上屏，标题立绘、文字与地图完整无裁切，无黑横条纹或二次缩放失配。**不能只设 `defScreenW/H` 而关闭 `enableHires`**（帧缓冲仍是 640×480，按 1024×768 布置的内容会被放大裁切，真机抓帧已证实）。
  - 启动前停止抢占上屏的 CananaFileManager `menu.py` / 双屏桥接 / 启动器进程，并向 `/run/banana/game.pid` 声明游戏 PID 完成 DRM 让屏。

- **掌机功能键补齐（引擎原生键位表）**
  - 新增 `bin/gen-keybindings.py`，每次启动生成 `$SAVE/data/PocketRM/$ID/keybindings.mkxp<VER>`（37 条绑定，`formVer=3`），保留全部默认绑定并追加 SELECT→Ctrl+Shift、START→F8、F(Guide)→F5，覆盖《魔力宝贝》脚本使用的 `Input::CTRL` / `SHIFT` / `F8` / `F5`。
  - 物理 A/B/X/Y/L/R、十字键、L3/R3 保持不变；R2 4x 快进与 F+Start 退出仍由 `pocketrm-hotkeys.py` 处理。RG DS Plus 实机 evdev→SDL→RGSS 全链路验证通过。

- **Ruby 1.8 / RGSS1 全脚本兼容链（012–020，9 个新补丁）**
  - `012` 裸 `else`→`ensure`；`013` 1.8 遗留语法；`014` 非法 UTF-8/代理字节净化；`015` AST 改写顶层 `@ivar` 为 `$pocketrm_top_<name>`（Ruby 3.1 顶层 `self=nil` 已冻结）；`016` 顶层 singleton class 类变量；`017` `Thread.critical=` 空垫片；`018` Windows DLL/Win32API 内存挂钩兼容；`019` 补空 `alias update` 与解除 `Input.update` 递归；`020` `Object#id`→`object_id` 别名。
  - 全部按 ASCII-8BIT 字节替换，GBK / Shift_JIS 原字节不变；离线验证 477/477 脚本全量编译 **0 失败**，全量加载仿真 0–398 **零异常**进入 `399:Main`。

- **性能修复：`021-gc-tune.rb`**
  - 游戏自带 `004:RM内存自动清理脚本` 默认 `GC_FREQ=1` + `GC_TRANSITION=true`，后台线程每秒一次全量 `GC.start`，MRI Ruby 3.1 GVL 下每次停顿约 100~160ms，GC 线程占 16% 单核 CPU，表现为周期性顿挫与整体运行慢。
  - 补丁仅改写两份有效脚本（跳过 `=begin` 注释副本）：`GC_FREQ 1→30`、`GC_TRANSITION true→false`、增量 `GC.start(full_mark: false, immediate_sweep: false)`。真机 GC 线程 8 秒 CPU 增量 +128 ticks → 0，会话日志 1415 行/146KB → 152~464 行/11~44KB。

- **创建角色 OOM 闪退修复：`022-minimap-memfix.rb`**
  - `295:小地图★改~~~~~#make_all_map` 原实现先创建 3200×3200 临时位图（地图 903 为 100×100 格，hires 下含孪生位图约 82MB），逐格 3 层共 3 万次 blt（双写 6 万次 GL draw）再缩小到 640×640；Panfrost 瞬态 GEM BO 积压使 shmem 冲至 461MB，触发 `rgss invoked oom-killer` / `Killed process mkxp-z`（退出码 137）。
  - 补丁按字节精确替换该方法：直接创建 640×640 目标，逐格 `stretch_blt` 到对应小格，从 z=2 向下遇到首个有效图块即停止。视觉等价，临时纹理 82MB → 约 3MB；真机峰值 shmem **461MB → 252MB**，稳定 193~219MB，可用内存约 302MB，无脚本异常。

- **启动器与视口细节**
  - `bin/pocketrm-picker.py` 缩小上屏封面下方标题字号。
  - `002-viewport-dispose.rb` 改为仅 RGSS3 生效，修复《King Exit》中途 `disposed sprite` 闪退，且不打断 RGSS1 的 Sprite 释放链。

### 真机验证汇总

| 项目 | 结果 |
|---|---|
| 分辨率 | `1024×768 / enableHires=true / framebufferScalingFactor=1.6`，抓帧完整铺满、无裁切 |
| 补丁链 | 21 个有效前置补丁，477 脚本编译 0 失败 |
| GC 线程 CPU（8 秒） | 优化前 +128 ticks → 优化后 0 |
| 创建角色峰值 shmem | 461MB（OOM） → 252MB，稳定 193~219MB |
| 按键 | A/B/X/Y/L/R/十字键不变；SELECT→Ctrl+Shift、START→F8、F→F5 实机通过 |
| 已知无害告警 | `ERROR: Could not restore CRTC`（退出时 DRM 恢复提示） |

### RTP 资源包（不在主包内）

三套 RTP 约 250 MB，请沿用 v0.2.11 已发布的附件：

- [PocketRM-RTP-XP.zip](https://github.com/xboo1985/PocketRM/releases/download/v0.2.11/PocketRM-RTP-XP.zip)
- [PocketRM-RTP-VX.zip](https://github.com/xboo1985/PocketRM/releases/download/v0.2.11/PocketRM-RTP-VX.zip)
- [PocketRM-RTP-VXAce.zip](https://github.com/xboo1985/PocketRM/releases/download/v0.2.11/PocketRM-RTP-VXAce.zip)

解压到任意一张卡的 `roms/rpgss/_rtp/{XP,VX,VXAce}/`，或直接把 ZIP 放进 `roms/rpgss/` 由首次启动自动解压。
