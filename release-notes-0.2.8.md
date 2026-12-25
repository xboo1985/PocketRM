## PocketRM v0.2.8

Shelf icon release for **RG DS / RG DS Plus**. The system shelf icon is replaced with a new 640×480 pixel poster (PocketRM wordmark, ruby and sword, pixel dialogue box, caped knight), and the same artwork is synced to the store tile and catalog card. Everything from v0.2.7 is included: title-screen auto covers extracted from the game package, EasyRPG-aligned gamepad mapping and **F + Start** force-quit.

### What's new in v0.2.8

- **New system shelf icon.** The artwork shipped in `porting/images/PocketRM.png` is replaced with the new 640×480 poster and installed to:
  - `apps/pocketrm/assets/icon.png` — the file referenced by the active theme's `icons.rpgss` (native main-menu shelf icon)
  - `apps/pocketrm/images/icon.png` — the store catalog card image
  - `tiles/media/box/PocketRM.png` and `tiles/media/label/PocketRM.png` — the store tile box/label art
- **README refreshed** in the style of the sibling `easyrpg-banana` project: centered header, version and download badges, unofficial notice, install steps, controls, pinned runtime table and credits, in English and Simplified Chinese.
- **Still included from v0.2.7** — `bin/auto-cover.py` offers no text placeholder cards: missing covers are decoded from the game's own title screen (`@title1_name` / `@title_name` in `Data/System.rvdata2` / `System.rxdata` / `System.rvdata`, then `Graphics/Titles1` / `Graphics/Titles` in loose files or `Game.rgss3a` / `Game.rgss2a` / `Game.rgssad`), scaled to the 320×448 shelf box with a blurred version of the same art as backdrop; `Titles2` foreground art is overlaid and custom XP title art (`Graphics/Pictures/Title-BG*.png`) is the fallback.

### Install

1. Download `PocketRM-v0.2.8-BananaOS-aarch64.zip`.
2. Extract it into `/data/store` on the first card (the ZIP root holds `apps/` and `tiles/` directly; no `store/` wrapper, no `roms/ports/` entries).
3. Open the **PocketRM** tile once — `launch.sh` registers the `[rpgss]` system and theme icon on first start. You can also run `sh /data/store/apps/pocketrm/install.sh` manually.
4. Put your own RPG Maker XP / VX / VX Ace game folders (with `Game.ini` / `Game.rgss3a` / `Game.rgss2a` / `Game.rgssad`) or `.zip` packs into `roms/rpgss/` on either card. The ZIP contains no commercial games.

To update the icon only, overwrite `/data/store/apps/pocketrm/assets/icon.png` and reopen the main menu or restart the UI.

### Pinned runtime

| Field | Value |
|---|---|
| Engine | mkxp-z 2.4.2 (commit `a8f9d9ee`, GLES backend) |
| Embedded Ruby | 3.1.3p185 |
| Runtime binary | `runtime/mkxp-z`, 19,411,640 bytes |
| Runtime SHA256 | `7ac59ff38778d3da3fcd01a2c6703c438dbb700f06b7dee39dbe4f43f5ae964c` |
| Private libs | 11 SONAME `.so` files in `runtime/lib/` |
| System libraries | SDL2 2.32 (dual-screen patched), SDL2_image 2.0.8, glibc / libm / libgcc_s / libstdc++ / zlib / ALSA |

### Verification

- `packaging/build-package.sh` rebuilt v0.2.8 from tag `v0.2.8`; the four icon copies inside the ZIP all hash to `cb86debac86a986d5c3b365053fb81e887ddaa3d1b5e02988fe95bd447de342a`.
- Ran `bin/auto-cover.py --dry-run` on the RG DS Plus with the installed v0.2.8 app: `made=0 skipped=2 no-title=0 would=0 failed=0` (existing covers left untouched).
- Device `/data/store/apps/pocketrm/VERSION` = `0.2.8`; all four device icon files match the ZIP hash above.
- v0.2.7 title-screen extraction was verified on device in a temporary root: `Asanuma.zip` (VX Ace, title image inside `Game.rgss3a`) and `光明王传说` (XP folder, custom `Graphics/Pictures/Title-BG.png`) each produced a 320×448 cover.

### Upgrade

Extract over the existing install and run `sh /data/store/apps/pocketrm/install.sh` (or open the tile once). Games, saves, caches and existing covers are preserved.

Manual install: `PocketRM-v0.2.8-BananaOS-aarch64.zip`. Checksums: `PocketRM-v0.2.8-SHA256SUMS.txt` (`4fd38b51e4802495aaff34c0fedea518c23bbe71eb22d737addec5f9e7539452`).

---

## PocketRM v0.2.8（简体中文）

面向 **RG DS / RG DS Plus** 的货架图标更新版本。系统货架图标换成新的 640×480 像素海报（PocketRM 字标、红宝石与剑、白色像素对话框、披风小骑士），同一张图同步到商店磁贴与目录卡片。v0.2.7 的全部内容照常包含：从游戏包解出标题画面的自动封面、对齐 EasyRPG 的手柄键位、**F + Start** 强制退出。

### v0.2.8 新增

- **全新系统货架图标。** `porting/images/PocketRM.png` 换成新的 640×480 海报，并安装到：
  - `apps/pocketrm/assets/icon.png` —— 当前主题 `icons.rpgss` 指向的主菜单原生货架图标
  - `apps/pocketrm/images/icon.png` —— 商店目录卡片图
  - `tiles/media/box/PocketRM.png` 与 `tiles/media/label/PocketRM.png` —— 商店磁贴 box/label 封面
- **README 重写为 `easyrpg-banana` 同款风格**：居中页头、版本与下载徽章、非官方声明、安装步骤、按键说明、固定运行时表与来源致谢，提供英文与简体中文两版。
- **v0.2.7 继续保留** —— `bin/auto-cover.py` 不再画文字占位卡：缺封面时从游戏自己的标题画面解码（读 `Data/System.rvdata2` / `System.rxdata` / `System.rvdata` 的 `@title1_name` / `@title_name`，再到散装文件或 `Game.rgss3a` / `Game.rgss2a` / `Game.rgssad` 加密档案里取 `Graphics/Titles1` / `Graphics/Titles`），等比缩放成 320×448 货架封面，空白处用同图模糊铺底；`Titles2` 前景图按同比例叠加，XP 自定义标题画面（`Graphics/Pictures/Title-BG*.png`）兜底。

### 安装方式

1. 下载 `PocketRM-v0.2.8-BananaOS-aarch64.zip`。
2. 解压到第一张卡的 `/data/store`（ZIP 顶层直接是 `apps/` 和 `tiles/`，没有 `store/` 外层，也没有 `roms/ports/` 入口）。
3. 打开 **PocketRM** 磁贴一次，`launch.sh` 首次启动会自动注册 `[rpgss]` 系统段与主题图标；也可以手动执行 `sh /data/store/apps/pocketrm/install.sh`。
4. 把你自己的 RPG Maker XP / VX / VX Ace 游戏文件夹（含 `Game.ini` / `Game.rgss3a` / `Game.rgss2a` / `Game.rgssad`）或 `.zip` 包放到任意一张卡的 `roms/rpgss/`。ZIP 不含任何商业游戏。

只替换图标：覆盖 `/data/store/apps/pocketrm/assets/icon.png` 后重开主菜单或重启 UI。

### 固定运行时

| 项目 | 值 |
|---|---|
| 引擎 | mkxp-z 2.4.2（提交 `a8f9d9ee`，GLES 后端） |
| 内置 Ruby | 3.1.3p185 |
| 运行时主程序 | `runtime/mkxp-z`，19,411,640 字节 |
| 运行时 SHA256 | `7ac59ff38778d3da3fcd01a2c6703c438dbb700f06b7dee39dbe4f43f5ae964c` |
| 私有库 | `runtime/lib/` 下 11 个 SONAME `.so` |
| 系统库 | SDL2 2.32（双屏补丁版）、SDL2_image 2.0.8、glibc / libm / libgcc_s / libstdc++ / zlib / ALSA |

### 验证

- 从 tag `v0.2.8` 用 `packaging/build-package.sh` 重新构建；ZIP 内四处图标哈希均为 `cb86debac86a986d5c3b365053fb81e887ddaa3d1b5e02988fe95bd447de342a`。
- 在 RG DS Plus 掌机上用已安装的 v0.2.8 运行 `bin/auto-cover.py --dry-run`：`made=0 skipped=2 no-title=0 would=0 failed=0`（已有封面未动）。
- 掌机 `/data/store/apps/pocketrm/VERSION` = `0.2.8`；四处图标文件与 ZIP 内哈希一致。
- v0.2.7 的标题画面提取已在掌机临时目录验证：`Asanuma.zip`（VX Ace，标题图在 `Game.rgss3a` 内）与 `光明王传说`（XP 文件夹，自定义 `Graphics/Pictures/Title-BG.png`）均生成 320×448 封面。

### 升级方式

覆盖解压后执行 `sh /data/store/apps/pocketrm/install.sh`（或打开磁贴一次）。游戏、存档、缓存与已有封面均保留。

手动安装包：`PocketRM-v0.2.8-BananaOS-aarch64.zip`；校验和：`PocketRM-v0.2.8-SHA256SUMS.txt`（`4fd38b51e4802495aaff34c0fedea518c23bbe71eb22d737addec5f9e7539452`）。