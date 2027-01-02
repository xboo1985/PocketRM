## PocketRM v0.3.5 — 黑屏防护与运行时库修复正式版（Orphan-bridge / Black-screen & Runtime Libraries Fix）

适用设备：**Anbernic RG DS / RG DS Plus（BananaOS 0.8.x，aarch64）**。已在 **RG DS Plus（BananaOS 0.8.3）真机**完成全流程验证（双屏启动器 → 语言选择 → 游戏网格 → 启动游戏 → `F+Start` 退出回启动器 → `START` 退出回 BananaOS 菜单），并通过 QEMU aarch64 17/17 专项测试。RG DS（非 Plus）为同一 aarch64 包，欢迎实测反馈。

> English summary: v0.3.5 restores the 11 bundled private `.so` libraries missing from the withdrawn v0.3.4 ZIP and hardens process/DRM cleanup to prevent the "black screen with backlight" caused by orphaned `easyrpg-app-bridge` processes holding DRM master. It keeps the proven 0.3.4 launcher, EasyRPG bridge and game-handoff logic unchanged, contains no watchdogs, and ships its matching source code in this release and tag `v0.3.5`.

### 下载与校验

| 文件 | 说明 |
|---|---|
| `PocketRM-v0.3.5-BananaOS-aarch64.zip` | 掌机安装包（18.4 MiB），顶层为 `apps/` 与 `tiles/`，安装到 `/data/store` |
| `PocketRM-v0.3.5-SHA256SUMS.txt` | 安装包 SHA256 校验文件（`sha256sum -c` 可校验） |
| `PocketRM-source-v0.3.5.tar.gz` | 本版本完整源代码归档（与 tag `v0.3.5` 一致；GitHub 自动生成的 Source code zip/tar.gz 也可直接使用） |

- 安装包 SHA256：`e4c4ed070559a9b08471ecf758ee62aa963bab85fc2ca5f99ef2eacd3f65d144`
- 问题安装包 **v0.3.3 / v0.3.4 的安装包已撤回**，请勿继续使用旧链接下载；本版 `v0.3.5` 取代它们。

### 为什么之前会“黑屏、有背光”？（根因说明）

1. **不是内核 panic，也不是 0.3.4 启动器代码坏了**：历史 11 次 `pstore` 记录均只有正常软件重启（`reboot: Restarting system`），无内核崩溃。同一套官方 0.3.4 启动器与双屏桥代码，在彻底清理旧进程并干净安装后可在 BananaOS 0.8.3 真机上稳定运行、正常进出游戏。
2. **真正的直接原因——孤儿桥占用双屏 DRM 推全黑帧**：旧版 `uninstall.sh` 和商店卸载钩子 `store-remove.sh` 只删文件、**不停止正在运行的桥进程**；若在 PocketRM 未完全退出（或后台残留）时覆盖安装/卸载，或上次异常退出留下无人接管的桥，孤儿 `easyrpg-app-bridge` 会继续独占上下两块 DSI 屏的 DRM master 并持续推黑画面（桥启动默认铺黑帧），导致黑屏有背光、BananaOS 菜单无法收回屏幕。
3. **v0.3.4 打包漏库**：官方 v0.3.4 zip 的 `runtime/lib/` 为空（漏了 11 个私有 `.so`），在系统缺少对应库的机器上 `mkxp-z` 无法启动游戏，建窗失败重试阶段双屏处于黑屏让渡状态。
4. **“SSH 断连”的常见伴随原因**：系统进入深度休眠后，BananaOS 0.8.3 的 `rtw88_8821cs` WiFi 驱动在唤醒时出现 `sdio read32/write8 failed -110` 超时并掉线重连，属于系统休眠唤醒层面的网络断连，并非内核已死。多次长按电源硬关机还会造成 exFAT 分区脏挂载，因此升级时请务必走正常退出与卸载流程。

### v0.3.5 具体修改

- **补回 11 个私有运行库**：`runtime/lib/` 恢复 `libbrotlicommon.so.1`、`libbrotlidec.so.1`、`libffi.so.8`、`libfreetype.so.6`、`libogg.so.0`、`libphysfs.so.1`、`libpixman-1.so.0`、`libpng16.so.16`、`libuchardet.so.0`、`libvorbis.so.0`、`libvorbisfile.so.3`（与 `BUILD.md` 清单一致）。
- **保留已验证的核心逻辑**：`Bridge` 类、双屏界面与游戏交接函数（`run_ui`、`_run_ui_loop`、`play_selected`、`launch_game` 等）经 AST 校验与官方 0.3.4 完全一致；`launch-game.sh`、`runtime/mkxp-z` 二进制与 `pkm-bridge-wrap` 保持原版。沿用 EasyRPG 桥（`pkm-bridge-wrap` + `easyrpg-app-bridge`），无自研替换桥。
- **启动前孤儿桥清理（`launch.sh`）**：在无活跃 PocketRM picker 时，清理已被 init 收养（`PPid=1`）的孤儿桥（先 TERM、0.5 秒后仍存活再 KILL），只清无主进程。
- **退出兜底清理（`launch.sh`）**：校验 pid 文件确为桥进程，连同其直接子进程 TERM 并轮询等待最多 1.5s，未退再 KILL；确认退出后清理 pid 与 `/dev/shm/easyrpg-app-top|bottom`，留 0.2s 内核释放 DRM master 缓冲再交还菜单。
- **异常退出完整停桥（`_bail`）**：改为调用 `Bridge.stop()` 完整回收桥与子进程并清理 SHM/pid，避免只发一次 TERM 就删掉 pid 文件导致桥失控。
- **卸载/移除先清残留**：`uninstall.sh` 与 `store-remove.sh` 删除程序目录前先终止残留 `pocketrm-picker.py`、PocketRM `launch.sh` 以及 pid 文件指向的桥和孤儿桥，并清理 pid/SHM。
- **干净轻量、可排查**：无自动关程序的看门狗、无周期性堆栈转储线程；仅在未捕获异常或 C 层段错误时追加写入 `/data/banana/logs/pocketrm-picker.err`，桥日志写入 `/data/banana/logs/pocketrm-app-bridge.log`（目录不可写时回退 `/tmp`）。
- **打包脚本修复**：`packaging/build-package.sh` 强制要求 `runtime/lib` 至少含一个 `.so*`，为空直接报错退出；给 `mkxp-z` 与私有库补 POSIX 可执行权限位；打包后复核 zip 内 `runtime/lib` 非空。

### 安装与升级（重要：先干净卸载旧版）

1. 完全退出 PocketRM 和正在运行的游戏，回到 BananaOS 主菜单。
2. **先卸载旧版本**（商店移除或文件管理器的卸载功能均可；卸载不会删除 `roms/rpgss` 下的游戏、封面、RTP 或存档）。**不要在 PocketRM 运行时覆盖解压或卸载。**
3. 安装 `PocketRM-v0.3.5-BananaOS-aarch64.zip`：
   - 方式 A（手动解压到卡 1）：把 zip 直接解压到 **`/data/store`**（顶层就是 `apps/`、`tiles/`），随后执行 `sh /data/store/install.sh` 补权限并注册（或在 Ports/SSH 运行 `sh /data/store/apps/pocketrm/install.sh`）；用 CananaFileManager 等工具解压时也请确认执行位/安装脚本已跑过。
   - 方式 B：通过支持该 zip 格式的商店安装方式安装后，首次打开磁贴时 `launch.sh` 也会自检并补跑 `install.sh`。
4. 点击主菜单 **PocketRM** 磁贴进入双屏启动器（首次按 **A** 选中文/English）；选游戏按 **A** 启动，游戏内 **`F + Start`** 退出回启动器，启动器内 **START**（或 0.6 秒内连按两次 B）退出回系统菜单。
5. 若曾在 Ports 目录放过测试用 `pkrm_watch.sh`（75 秒自动关闭的监护脚本），请删除，避免误运行。

### 从源码构建

源码布局：`packaging/app/` 对应掌机上的 `/data/store/apps/pocketrm/`，`packaging/install-package.sh` 对应安装包顶层 `install.sh`，`packaging/build-package.sh` 为打包脚本。

`mkxp-z` 引擎交叉编译方法见仓库 `BUILD.md`。准备好含 `mkxp-z` 与 `lib/`（11 个私有 `.so`）的运行时目录后执行：

```sh
POCKETRM_RUNTIME_DIR=/path/to/runtime sh packaging/build-package.sh
# 或从含 PocketRM/runtime/ 目录的运行时 zip 抽取：
POCKETRM_RUNTIME_ZIP=/path/to/PocketRM-runtime.zip sh packaging/build-package.sh
```

产物位于 `dist/PocketRM-v0.3.5-BananaOS-aarch64.zip` 与同目录 `PocketRM-v0.3.5-SHA256SUMS.txt`。
