## PocketRM v0.2.9

Store packaging release for **BananaOS China Edition**. Adds the pre-remove hook the Store needs so PocketRM can be listed in zjz1012/BananaLinux's `store/catalog.json` and removed cleanly from the Store. No gameplay changes.

### What's new in v0.2.9

- **Store pre-remove hook** (`store-remove.sh`): removes PocketRM's `[rpgss]` section from `/data/banana/systems.conf` and restores the theme's shelf icon mapping, without deleting the app folder itself — the Store cleans up the folder afterwards. Games, covers, saves and settings under `roms/rpgss/` stay untouched.
- **Store catalog compatibility**: the China Edition catalog points `package.root` at `apps/pocketrm` inside this ZIP, `post_install` to `install.sh`, and `pre_remove` to `store-remove.sh`.
- **Everything from v0.2.8** — new 640×480 shelf icon, title-screen auto covers from the game package, EasyRPG-aligned controls, **F + Start** force-quit.

### Install

1. Download `PocketRM-v0.2.9-BananaOS-aarch64.zip`.
2. Extract it into `/data/store` on the first card (the ZIP root holds `apps/` and `tiles/` directly).
3. Open the **PocketRM** tile once — `launch.sh` registers the `[rpgss]` system and theme icon on first start.
4. Put RPG Maker XP / VX / VX Ace games (folders with `Game.ini` / `Game.rgss3a` / `Game.rgss2a` / `Game.rgssad`, or `.zip` packs) into `roms/rpgss/` on either card.

### Pinned runtime

| Field | Value |
|---|---|
| Engine | mkxp-z 2.4.2 (commit `a8f9d9ee`, GLES backend) |
| Embedded Ruby | 3.1.3p185 |
| Runtime binary | `runtime/mkxp-z`, 19,411,640 bytes |
| Runtime SHA256 | `7ac59ff38778d3da3fcd01a2c6703c438dbb700f06b7dee39dbe4f43f5ae964c` |

### Verification

- Built from tag `v0.2.9` with `packaging/build-package.sh`; ZIP contains `apps/pocketrm/store-remove.sh` and `apps/pocketrm/VERSION` = `0.2.9`.
- `sh -n` passes on `store-remove.sh`.
- Checked the Store installer rules (`rocknixds-store` `extract_zip` / `install` / `remove`): `root=apps/pocketrm`, `check=launch.sh`, `version_file=VERSION`, `version_match="([0-9]+(?:[.][0-9]+)*)"`, `post_install=install.sh`, `pre_remove=store-remove.sh`.

### Upgrade

Extract over the existing install and run `sh /data/store/apps/pocketrm/install.sh` (or open the tile once). Games, saves, caches and existing covers are preserved.

Manual install: `PocketRM-v0.2.9-BananaOS-aarch64.zip`. Checksums: `PocketRM-v0.2.9-SHA256SUMS.txt`.

---

## PocketRM v0.2.9（简体中文）

面向 **BananaOS 国区（China Edition）** 的商店打包版本。补上商店要求的卸载前钩子，使 PocketRM 可以收录进 zjz1012/BananaLinux 的 `store/catalog.json` 并从商店干净卸载。游戏运行逻辑没有改动。

### v0.2.9 新增

- **商店卸载前钩子**（`store-remove.sh`）：从 `/data/banana/systems.conf` 移除 PocketRM 的 `[rpgss]` 段并还原主题货架图标映射，不删除应用目录本身——目录由商店随后清理。`roms/rpgss/` 下的游戏、封面、存档和设置全部保留。
- **商店目录适配**：国区目录中 `package.root` 指向本 ZIP 内的 `apps/pocketrm`，`post_install` 为 `install.sh`，`pre_remove` 为 `store-remove.sh`。
- **v0.2.8 内容照常包含** —— 全新 640×480 货架图标、从游戏包内解出标题画面的自动封面、对齐 EasyRPG 的手柄键位、**F + Start** 强制退出。

### 安装方式

1. 下载 `PocketRM-v0.2.9-BananaOS-aarch64.zip`。
2. 解压到第一张卡的 `/data/store`（ZIP 顶层直接是 `apps/` 和 `tiles/`）。
3. 打开 **PocketRM** 磁贴一次，`launch.sh` 首次启动会自动注册 `[rpgss]` 系统段与主题图标。
4. 把 RPG Maker XP / VX / VX Ace 游戏（含 `Game.ini` / `Game.rgss3a` / `Game.rgss2a` / `Game.rgssad` 的文件夹，或 `.zip` 包）放到任意一张卡的 `roms/rpgss/`。

### 固定运行时

| 项目 | 值 |
|---|---|
| 引擎 | mkxp-z 2.4.2（提交 `a8f9d9ee`，GLES 后端） |
| 内置 Ruby | 3.1.3p185 |
| 运行时主程序 | `runtime/mkxp-z`，19,411,640 字节 |
| 运行时 SHA256 | `7ac59ff38778d3da3fcd01a2c6703c438dbb700f06b7dee39dbe4f43f5ae964c` |

### 验证

- 从 tag `v0.2.9` 用 `packaging/build-package.sh` 重新构建；ZIP 内包含 `apps/pocketrm/store-remove.sh`，且 `apps/pocketrm/VERSION` = `0.2.9`。
- `store-remove.sh` 通过 `sh -n`。
- 对照商店安装器（`rocknixds-store` 的 `extract_zip` / `install` / `remove`）核对：`root=apps/pocketrm`、`check=launch.sh`、`version_file=VERSION`、`version_match="([0-9]+(?:[.][0-9]+)*)"`、`post_install=install.sh`、`pre_remove=store-remove.sh`。

### 升级方式

覆盖解压后执行 `sh /data/store/apps/pocketrm/install.sh`（或打开磁贴一次）。游戏、存档、缓存与已有封面均保留。

手动安装包：`PocketRM-v0.2.9-BananaOS-aarch64.zip`；校验和：`PocketRM-v0.2.9-SHA256SUMS.txt`。