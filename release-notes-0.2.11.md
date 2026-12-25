## PocketRM v0.2.11

An RTP-packaging release for **BananaOS 0.8.1** on RG DS / RG DS Plus. The app ZIP stays tiny: RTP is now three separate optional assets you download and extract yourself. RTP lookup covers both cards again, a dropped RTP ZIP unpacks itself, and one more class of old-script crashes is fixed.

### What's new in v0.2.11

- **RTP is no longer bundled — download and extract it yourself.** The three official RTP sets total ~250 MB (mostly PNG/OGG that does not compress further), so the app package stays at 11.2 MiB. Take the pack(s) you need from the Release assets below and extract them into `roms/rpgss/_rtp/{XP,VX,VXAce}/` on either card. Quick check: `_rtp/VXAce/Graphics/Titles1/Fountain.png` exists. Games that rely on RTP without it still fail at startup with `No such file or directory - Graphics/Titles1/Fountain`.
- **Drop-in RTP ZIP convenience.** Instead of extracting by hand, put `PocketRM-RTP-XP.zip` / `PocketRM-RTP-VX.zip` / `PocketRM-RTP-VXAce.zip` into `<card>/roms/rpgss/`. `launch-game.sh` unpacks it into `<card>/roms/rpgss/_rtp/<ENG>/` on the next game start and remembers the source ZIP via `_rtp/.<ENG>.zip-stamp`, so it happens once. File names must match exactly; the ZIP root is already `<ENG>/Audio|Graphics|Fonts`.
- **Both-card RTP lookup.** The old launcher stopped at the first card that had a `_rtp` folder (`break`), so RTP on `/data` was ignored whenever SD2 had `_rtp`. v0.2.11 adds every existing `{XP,VX,VXAce}` folder from `/run/sd2/roms/rpgss/_rtp` and `/data/roms/rpgss/_rtp` to `mkxp.json` `RTP` and logs `RTP: …` into `launcher.log`.
- **Ruby 1.8 attribute compat (`patches/001-ruby18-attrs.rb`).** Old RGSS scripts write `attr_accessor :$book1`: Ruby 1.8 tolerated it, Ruby 3.1 raises `NameError: invalid attribute name '$book1'` while the script file loads. The new preload patch filters `$`-prefixed names out of `attr_accessor` / `attr_reader` / `attr_writer` and leaves everything else unchanged. Fixes the 2005 RMXP title *黑暗圣剑传说* (`blackan`, `002:Game_Temp:58`).
- **Everything from v0.2.10** — Win32API fallback patch, per-run readable logs, v0.2.9 store pre-remove hook.

### RTP packs (optional, not included in the app ZIP)

Official KADOKAWA/Enterbrain RTP, repacked unmodified:

| Release asset | Engine | Download | Extracted | Extract to | SHA256 |
|---|---|---|---|---|---|
| `PocketRM-RTP-XP.zip` | RPG Maker XP (RGSS1) | 19.0 MiB | 20.3 MB | `roms/rpgss/_rtp/XP/` | `e4eea94372a2b026cea27f3ae76ea3ae82d7a408e43f5148badb2352311e2fc0` |
| `PocketRM-RTP-VX.zip` | RPG Maker VX (RGSS2) | 34.2 MiB | 39.0 MB | `roms/rpgss/_rtp/VX/` | `8ab7ddea5ca0a53d60e83710e25a0a2aee168c780d6b326527dbab8bd9748883` |
| `PocketRM-RTP-VXAce.zip` | RPG Maker VX Ace (RGSS3) | 189.6 MiB | 193.2 MB | `roms/rpgss/_rtp/VXAce/` | `ff382954c244388bfcf604708688b5b1a103ee0ccd287356bf3376cabc22b4f6` |

Extract to `<card>/roms/rpgss/_rtp/` so the layout is `_rtp/XP/{Graphics,Audio}`, `_rtp/VX/{Graphics,Audio,Fonts}`, `_rtp/VXAce/{Graphics,Audio,Fonts}`. The official downloads are `https://dl.komodo.jp/rpgmakerweb/run-time-packages/{xp_rtp104e.exe,vx_rtp102e.zip,RPGVXAce_RTP.zip}` (the EXEs are Inno Setup archives; use `innoextract`).

### Install / upgrade

1. Download `PocketRM-v0.2.11-BananaOS-aarch64.zip`.
2. Extract it into `/data/store` on the first card (the ZIP root holds `apps/` and `tiles/` directly). Extracting over an existing install upgrades in place; games, saves, caches and covers are preserved.
3. Run `sh /data/store/apps/pocketrm/install.sh` (or open the **PocketRM** tile once) to register the `[rpgss]` system and the theme icon again.
4. Need RTP? Download the pack(s) above and extract them yourself into `roms/rpgss/_rtp/` (or drop the ZIPs into `roms/rpgss/` and let the launcher unpack them on first start).

### Pinned runtime

| Field | Value |
|---|---|
| Engine | mkxp-z 2.4.2 (commit `a8f9d9ee`, GLES backend) |
| Embedded Ruby | 3.1.3p185 |
| Runtime binary | `runtime/mkxp-z`, 19,411,640 bytes |
| Runtime SHA256 | `7ac59ff38778d3da3fcd01a2c6703c438dbb700f06b7dee39dbe4f43f5ae964c` |

### Verification

- Built from tag `v0.2.11` with `packaging/build-package.sh`; ZIP contains `apps/pocketrm/patches/001-ruby18-attrs.rb`, `apps/pocketrm/VERSION` = `0.2.11`.
- `bash -n` passes on `launch-game.sh`; `sh -n` passes on `install.sh`, `uninstall.sh`, `store-remove.sh`, `launch.sh`.
- RTP ZIPs unpack to `XP/…` (881 files), `VX/…` (440 files), `VXAce/…` (779 files) with `VXAce/Graphics/Titles1/Fountain.png` present; SHA256 above.
- RTP lookup logic: `launch-game.sh` adds every existing `{XP,VX,VXAce}` under both `_rtp` roots to `mkxp.json` `RTP` and logs them as `RTP: …`; the ZIP auto-unpack is skipped once `_rtp/.<ENG>.zip-stamp` matches the source ZIP.
- On device: *黑暗圣剑传说* (`blackan`) with both `000-win32-stub.rb` and `001-ruby18-attrs.rb` preloaded gets past script loading into its game loop (previous runs died at `002:Game_Temp:58`).

Manual install: `PocketRM-v0.2.11-BananaOS-aarch64.zip`. Checksums: `PocketRM-v0.2.11-SHA256SUMS.txt`.

---

## PocketRM v0.2.11（简体中文）

面向 **BananaOS 0.8.1**（RG DS / RG DS Plus）的 RTP 打包方式更新版本。应用 ZIP 保持轻量：RTP 改为三个单独的可选附件，由你自行下载并解压；RTP 搜索重新覆盖两张卡；丢在卡上的 RTP ZIP 会自动展开；另外再修掉一类老脚本导致的秒退。

### v0.2.11 新增

- **RTP 不再随主包分发，需自行下载解压** —— 三套官方 RTP 合计约 250 MB（几乎全是 PNG/OGG，再压缩也小不了多少），所以主包保持 11.2 MiB。到下面的 Release 附件里按需下载，解压到任意一张卡的 `roms/rpgss/_rtp/{XP,VX,VXAce}/`。快速检查：`_rtp/VXAce/Graphics/Titles1/Fountain.png` 存在即 VX Ace 已就位。缺少 RTP 的游戏仍会在启动时报 `No such file or directory - Graphics/Titles1/Fountain` 秒退。
- **省事做法：把 RTP ZIP 丢进卡里自动展开** —— 不想手动解压的话，把 `PocketRM-RTP-XP.zip` / `PocketRM-RTP-VX.zip` / `PocketRM-RTP-VXAce.zip` 放到 `<卡>/roms/rpgss/` 下，`launch-game.sh` 下次启动游戏时会自动解到同卡 `roms/rpgss/_rtp/<ENG>/`，并用 `_rtp/.<ENG>.zip-stamp` 记住源 ZIP，只展开一次。文件名必须完全一致；ZIP 内顶层就是 `<ENG>/Audio|Graphics|Fonts`。
- **双卡 RTP 搜索修复** —— 旧版启动脚本见到第一张卡有 `_rtp` 就 `break`，SD2 有 `_rtp` 时 `/data` 上的 RTP 会被忽略。v0.2.11 把 `/run/sd2/roms/rpgss/_rtp` 和 `/data/roms/rpgss/_rtp` 下实际存在的 `{XP,VX,VXAce}` 子目录全部写进 `mkxp.json` 的 `RTP`，并在 `launcher.log` 记一行 `RTP: …`。
- **Ruby 1.8 属性名兼容（`patches/001-ruby18-attrs.rb`）** —— 老 RGSS 脚本写 `attr_accessor :$book1`：Ruby 1.8 不报错，Ruby 3.1 在脚本加载阶段抛 `NameError: invalid attribute name '$book1'`。新的前置补丁把 `$` 开头的名字从 `attr_accessor` / `attr_reader` / `attr_writer` 里过滤掉，其余照常定义。修复 2005 年的 RMXP 作品《黑暗圣剑传说》（`blackan`，`002:Game_Temp:58`）。
- **v0.2.10 内容照常包含** —— Win32API 兜底补丁、每局可读日志；以及 v0.2.9 的商店卸载前钩子。

### RTP 资源包（可选，不在应用 ZIP 内）

KADOKAWA/Enterbrain 官方 RTP，原样重新打包：

| Release 附件 | 引擎 | 下载体积 | 解压后 | 解压到 | SHA256 |
|---|---|---|---|---|---|
| `PocketRM-RTP-XP.zip` | RPG Maker XP（RGSS1） | 19.0 MiB | 20.3 MB | `roms/rpgss/_rtp/XP/` | `e4eea94372a2b026cea27f3ae76ea3ae82d7a408e43f5148badb2352311e2fc0` |
| `PocketRM-RTP-VX.zip` | RPG Maker VX（RGSS2） | 34.2 MiB | 39.0 MB | `roms/rpgss/_rtp/VX/` | `8ab7ddea5ca0a53d60e83710e25a0a2aee168c780d6b326527dbab8bd9748883` |
| `PocketRM-RTP-VXAce.zip` | RPG Maker VX Ace（RGSS3） | 189.6 MiB | 193.2 MB | `roms/rpgss/_rtp/VXAce/` | `ff382954c244388bfcf604708688b5b1a103ee0ccd287356bf3376cabc22b4f6` |

解压到 `<卡>/roms/rpgss/_rtp/`，最终为 `_rtp/XP/{Graphics,Audio}`、`_rtp/VX/{Graphics,Audio,Fonts}`、`_rtp/VXAce/{Graphics,Audio,Fonts}`。官方原始下载地址：`https://dl.komodo.jp/rpgmakerweb/run-time-packages/{xp_rtp104e.exe,vx_rtp102e.zip,RPGVXAce_RTP.zip}`（EXE 是 Inno Setup 安装包，需用 `innoextract` 解）。

### 安装 / 升级

1. 下载 `PocketRM-v0.2.11-BananaOS-aarch64.zip`。
2. 解压到第一张卡的 `/data/store`（ZIP 顶层直接是 `apps/` 和 `tiles/`）。覆盖解压即为升级，游戏、存档、缓存与封面都保留。
3. 执行 `sh /data/store/apps/pocketrm/install.sh`（或打开 **PocketRM** 磁贴一次）重新注册 `[rpgss]` 系统段与主题图标。
4. 需要 RTP？下载上面的资源包并自行解压到 `roms/rpgss/_rtp/`（或把 ZIP 直接放进 `roms/rpgss/`，启动器首次启动游戏时自动展开）。

### 固定运行时

| 项目 | 值 |
|---|---|
| 引擎 | mkxp-z 2.4.2（提交 `a8f9d9ee`，GLES 后端） |
| 内置 Ruby | 3.1.3p185 |
| 运行时主程序 | `runtime/mkxp-z`，19,411,640 字节 |
| 运行时 SHA256 | `7ac59ff38778d3da3fcd01a2c6703c438dbb700f06b7dee39dbe4f43f5ae964c` |

### 验证

- 从 tag `v0.2.11` 用 `packaging/build-package.sh` 构建；ZIP 内含 `apps/pocketrm/patches/001-ruby18-attrs.rb`，`apps/pocketrm/VERSION` = `0.2.11`。
- `launch-game.sh` 通过 `bash -n`；`install.sh`、`uninstall.sh`、`store-remove.sh`、`launch.sh` 通过 `sh -n`。
- RTP ZIP 解出来分别是 `XP/…`（881 个文件）、`VX/…`（440 个）、`VXAce/…`（779 个），含 `VXAce/Graphics/Titles1/Fountain.png`；SHA256 见上表。
- RTP 搜索逻辑：`launch-game.sh` 把两张卡 `_rtp` 下实际存在的 `{XP,VX,VXAce}` 全部写进 `mkxp.json` 的 `RTP`，并在 `launcher.log` 写一行 `RTP: …`；ZIP 自动展开在 `_rtp/.<ENG>.zip-stamp` 与源 ZIP 匹配后即跳过。
- 实机：《黑暗圣剑传说》（`blackan`）在 `000-win32-stub.rb` 与 `001-ruby18-attrs.rb` 两个前置补丁下越过脚本加载并持续运行在游戏循环内（此前在 `002:Game_Temp:58` 秒退）。

手动安装包：`PocketRM-v0.2.11-BananaOS-aarch64.zip`；校验和：`PocketRM-v0.2.11-SHA256SUMS.txt`。