## PocketRM v0.2.10

A compatibility release for **BananaOS 0.8.1** on RG DS / RG DS Plus. It stops a whole class of "game closes itself right after you pick it" failures, and makes the next unexplained exit fully diagnosable from the device.

### What's new in v0.2.10

- **Win32API fallback (`preloadScript` patch)** — RPG Maker-era Japanese games routinely call `Win32API.new('kernel32', ...)` / `Win32API.new('user32', ...)` for volume control, fake fullscreen or Aero shake. mkxp-z implements `Win32API` through MiniFFI, which raises `RuntimeError` when the DLL can't be loaded — and that call happens while the game's scripts are loading, so the game dies before its title screen. The new `patches/000-win32-stub.rb` wraps `initialize`: a library that can't be loaded becomes a no-op object whose `call` returns 0, while libraries that do load keep the original behaviour. Fixes for example `King Exit` (`155:音量調整` → `kernel32`) and `Fanastasis` (`199:【差替】エセフルスクリーン` → `user32`).
- **Per-run logs you can actually read** — `launch-game.sh` used to print diagnostics to stdout, which the front end discards. Now every run writes `roms/savestates/rpgss/<game>/logs/launcher.log` with start time, game path, RGSS version, preload patches, the effective config (`mkxp-last.json`), exit code, duration and exit class; the tail of `session.log` (last 40 lines) is appended after exit. `session.log` is no longer truncated in place — the previous run is kept as `session.prev.log`. A global one-line summary goes to `roms/rpgss/.pocketrm-launch.log`.
- **Everything from v0.2.9** — Store pre-remove hook and China Edition catalog compatibility.

### Install / upgrade

1. Download `PocketRM-v0.2.10-BananaOS-aarch64.zip`.
2. Extract it into `/data/store` on the first card (the ZIP root holds `apps/` and `tiles/` directly). Extracting over an existing install upgrades in place; games, saves, caches and covers are preserved.
3. Run `sh /data/store/apps/pocketrm/install.sh` (or open the **PocketRM** tile once) to register the `[rpgss]` system and the theme icon again.

### Pinned runtime

| Field | Value |
|---|---|
| Engine | mkxp-z 2.4.2 (commit `a8f9d9ee`, GLES backend) |
| Embedded Ruby | 3.1.3p185 |
| Runtime binary | `runtime/mkxp-z`, 19,411,640 bytes |
| Runtime SHA256 | `7ac59ff38778d3da3fcd01a2c6703c438dbb700f06b7dee39dbe4f43f5ae964c` |

### Verification

- Built from tag `v0.2.10` with `packaging/build-package.sh`; ZIP contains `apps/pocketrm/patches/000-win32-stub.rb`, `apps/pocketrm/VERSION` = `0.2.10`.
- `bash -n` passes on `launch-game.sh`; `sh -n` passes on `install.sh`, `uninstall.sh`, `store-remove.sh`, `launch.sh`.
- `mkxp.json` generated for a game carries `preloadScript` pointing at `<save>/patches/000-win32-stub.rb`; MKXP-Z runs `preloadScript` before the game's script array.
- On device: a game that previously died with `Failed loading kernel32` now reaches its title screen with `PocketRM: Win32API kernel32!<func> 不可用，已按空操作处理` in `session.log`.

Manual install: `PocketRM-v0.2.10-BananaOS-aarch64.zip`. Checksums: `PocketRM-v0.2.10-SHA256SUMS.txt`.

---

## PocketRM v0.2.10（简体中文）

面向 **BananaOS 0.8.1**（RG DS / RG DS Plus）的兼容性版本。解决"选中游戏后立刻退回货架"的一整类问题，并让下一次说不清的退出可以在掌机上直接查到原因。

### v0.2.10 新增

- **Win32API 兜底（`preloadScript` 前置补丁）** —— RPG Maker 时代的日系游戏普遍用 `Win32API.new('kernel32', ...)` / `Win32API.new('user32', ...)` 做音量、假全屏、Aero 抖动。mkxp-z 的 `Win32API` 由 MiniFFI 实现，找不到对应 DLL 时在 `initialize` 里直接抛 `RuntimeError`，而这个调用发生在脚本加载阶段，于是游戏还没到标题画面就退出。新增的 `patches/000-win32-stub.rb` 给 `initialize` 包一层 rescue：加载不到的库变成"哑对象"，`call` 一律返回 0；能加载的库仍走原实现。已修掉 `King Exit`（`155:音量調整` 要 `kernel32`）和 `Fanastasis`（`199:【差替】エセフルスクリーン` 要 `user32`）这类闪退。
- **每局一份可读日志** —— `launch-game.sh` 原来的诊断信息只打 stdout，被前端丢掉。现在每局写 `roms/savestates/rpgss/<游戏>/logs/launcher.log`：启动时间、游戏路径、RGSS 版本、前置补丁、生效配置（另存 `mkxp-last.json`）、退出码、运行时长、退出类型；退出后自动追加 `session.log` 尾部 40 行。`session.log` 不再被就地覆盖，上一份保留为 `session.prev.log`；另有一行全局摘要写入 `roms/rpgss/.pocketrm-launch.log`。
- **v0.2.9 内容照常包含** —— 商店卸载前钩子与国区目录适配。

### 安装 / 升级

1. 下载 `PocketRM-v0.2.10-BananaOS-aarch64.zip`。
2. 解压到第一张卡的 `/data/store`（ZIP 顶层直接是 `apps/` 和 `tiles/`）。覆盖解压即为升级，游戏、存档、缓存与封面都保留。
3. 执行 `sh /data/store/apps/pocketrm/install.sh`（或打开 **PocketRM** 磁贴一次）重新注册 `[rpgss]` 系统段与主题图标。

### 固定运行时

| 项目 | 值 |
|---|---|
| 引擎 | mkxp-z 2.4.2（提交 `a8f9d9ee`，GLES 后端） |
| 内置 Ruby | 3.1.3p185 |
| 运行时主程序 | `runtime/mkxp-z`，19,411,640 字节 |
| 运行时 SHA256 | `7ac59ff38778d3da3fcd01a2c6703c438dbb700f06b7dee39dbe4f43f5ae964c` |

### 验证

- 从 tag `v0.2.10` 用 `packaging/build-package.sh` 构建；ZIP 内含 `apps/pocketrm/patches/000-win32-stub.rb`，`apps/pocketrm/VERSION` = `0.2.10`。
- `launch-game.sh` 通过 `bash -n`；`install.sh`、`uninstall.sh`、`store-remove.sh`、`launch.sh` 通过 `sh -n`。
- 为游戏生成的 `mkxp.json` 里 `preloadScript` 指向 `<存档>/patches/000-win32-stub.rb`，mkxp-z 在游戏脚本数组之前执行它。
- 实机：原先报 `Failed loading kernel32` 秒退的游戏能进标题画面，`session.log` 里出现 `PocketRM: Win32API kernel32!<func> 不可用，已按空操作处理`。

手动安装包：`PocketRM-v0.2.10-BananaOS-aarch64.zip`；校验和：`PocketRM-v0.2.10-SHA256SUMS.txt`。
