<p align="center"><strong>English</strong> · <a href="README.zh-CN.md">简体中文</a></p>

<h1 align="center">PocketRM</h1>

<p align="center">
  <a href="assets/logo.png"><img src="assets/logo.png" width="240" alt="PocketRM icon"></a>
</p>

<p align="center">
  <a href="https://github.com/xboo1985/PocketRM/releases"><img src="assets/current-release.svg" alt="Current release"></a>
  <a href="https://github.com/xboo1985/PocketRM/releases"><img src="assets/github-downloads.svg" alt="Total GitHub release asset downloads"></a>
</p>

<p align="center">An RPG Maker XP / VX / VX Ace runtime for the Anbernic RG DS / RG DS Plus on BananaOS — drop games into <code>roms/rpgss/</code>, pick them straight from the native system shelf and play with EasyRPG-aligned controls.</p>

> **Unofficial.** PocketRM is an unofficial app for BananaOS. It is not made, endorsed or supported by the BananaOS developers, and is not affiliated with them. Support and bug reports go to this project's own [issue tracker](https://github.com/xboo1985/PocketRM/issues), not to the BananaOS project.

<p align="center"><a href="https://github.com/xboo1985/PocketRM/releases/tag/v0.2.11"><strong>v0.2.11 · Stable</strong></a> · BananaOS 0.8.1</p>

<p align="center">
  <a href="https://github.com/xboo1985/PocketRM/releases/download/v0.2.11/PocketRM-v0.2.11-BananaOS-aarch64.zip"><strong>Download ZIP · AArch64 · 11.2 MiB</strong></a> · <a href="#install-on-bananaos">Install</a> · <a href="#rtp-packs-optional">RTP packs</a> · <a href="THIRD_PARTY_NOTICES.md">Credits and sources</a>
</p>

## What this is

PocketRM runs **RPG Maker XP / VX / VX Ace** games on the Anbernic RG DS Plus. The engine is [mkxp-z](https://github.com/mkxp-z/mkxp-z) 2.4.2 (C++ / MRI Ruby 3.1.3, OpenGL ES rendering, ALSA audio), adapted for this KMSDRM-only handheld. The app follows the BananaOS store-app layout of its sibling project [easyrpg-banana](https://github.com/xboo1985/easyrpg-banana): it lives at `/data/store/apps/pocketrm/` and registers as a native system through the `[rpgss]` section of `systems.conf` — there is no Ports menu entry.

- **Native system shelf** — every game folder or `.zip` under `roms/rpgss/` is listed in the main-menu **RPG Maker** row; selecting one launches it directly. Folder games need no renaming or compression: `auto-cover.py` creates a `<name>.rgssdir` pointer file so the shelf can list the folder.
- **Title-screen auto covers (v0.2.7)** — games without a cover get one extracted from their own title screen: `auto-cover.py` reads `@title1_name` / `@title_name` from `Data/System.rvdata2` (XP: `System.rxdata` / `System.rvdata`), locates the image under `Graphics/Titles1` (VX / VX Ace) or `Graphics/Titles` (XP) in loose files or inside `Game.rgss3a` / `Game.rgss2a` / `Game.rgssad` archives, and scales it to the 320×448 `media/box/<stem>.png` shelf box. `Titles2` foreground art is overlaid at the same scale; custom XP title art (`Graphics/Pictures/Title-BG*.png`) is the fallback. No text placeholder cards are generated; games without a title image simply stay without a cover.
- **EasyRPG-aligned controls and force-quit (v0.2.4 / v0.2.5)** — `launch-game.sh` exports `SDL_GAMECONTROLLERCONFIG` so the labels match EasyRPG on the same device: **A** confirm, **B** cancel/menu, **Y** dash (Shift), **X** extra key, **L/R** page, D-pad directions. While a game runs, **F + Start** sends SIGTERM through the system `/usr/libexec/banana/gw-hotkeys` and returns to the shelf.
- **Zip cache and save placement** — `.zip` games are unpacked to a writable cache (`roms/rpgss/.pocketrm-cache/<md5>/`); the game folder itself is never written to. Saves go to `roms/savestates/rpgss/<gameID>/data/` on the same card as the game; each run writes `logs/launcher.log` (path, RGSS version, effective config, exit code, duration) and `logs/session.log` (engine output, previous run kept as `session.prev.log`).
- **Win32API fallback (v0.2.10)** — RPG Maker-era games call `Win32API.new('kernel32' / 'user32', ...)` for volume, fake fullscreen or window tricks. mkxp-z's MiniFFI raises `RuntimeError` when the DLL is missing, which happens while the game's scripts load — the game then dies before its title screen. `patches/000-win32-stub.rb` is now run through `mkxp.json` `preloadScript`, turning an unloadable library into a no-op whose `call` returns 0; libraries that do load keep the original behaviour.
- **Ruby 1.8 attribute compat (v0.2.11)** — old RGSS scripts write `attr_accessor :$book1`. Ruby 1.8 tolerated it, Ruby 3.1 raises `NameError: invalid attribute name '$book1'` while the scripts load. `patches/001-ruby18-attrs.rb` (also run via `preloadScript`) filters `$`-prefixed names out of `attr_accessor` / `attr_reader` / `attr_writer` and keeps the rest unchanged; fixes e.g. the 2005 RMXP title *黑暗圣剑传说* (`blackan`, `002:Game_Temp:58`).
- **RTP as separate optional packs (v0.2.11)** — the three official RTP sets are ~250 MB and are **not** bundled in the app ZIP (still 11.2 MiB). Download `PocketRM-RTP-XP.zip` / `PocketRM-RTP-VX.zip` / `PocketRM-RTP-VXAce.zip` from the Release assets and extract them yourself into `roms/rpgss/_rtp/{XP,VX,VXAce}/`; or drop the ZIPs into `roms/rpgss/` and `launch-game.sh` unpacks them on first launch. See [RTP packs](#rtp-packs-optional).
- **Both-card RTP search (v0.2.11)** — RTP folders found on either card (`/run/sd2/roms/rpgss/_rtp`, `/data/roms/rpgss/_rtp`) all go into `mkxp.json` `RTP` and are logged as `RTP: …` in `launcher.log`; earlier builds stopped at the first card that had `_rtp`.
- **Script compatibility fixes (v0.2.6)** — when a game ships both `Game.rgss3a` and a loose `Data/Scripts.rvdata2`, the game directory is put first in `mkxp.json` `patches` so loose compatibility scripts override the stale copy inside the archive; the game's own `mkxp.json` is merged as a base.
- **Bundled runtime** — a statically linked Ruby 3.1.3p185, OpenAL-soft, SDL2_sound and theoraplay plus 11 private SONAME libraries in `runtime/lib/`; graphics use the handheld's system SDL2 (dual-screen patched) and SDL2_image, audio uses ALSA.
- **Dual-screen game wall (v0.3.0)** — opening the PocketRM tile from the Store now shows a launcher instead of nothing: a 4×2 cover wall on the **top** panel (8 games per page, D-pad to move, X to filter by card, Y for settings) and a detail page on the **bottom** panel (engine version, card, size, path, synopsis, save count and last-save time, RTP readiness, cover/cache/font checks, button bar). It draws into the system's existing DRM dual-screen bridge (`/dev/shm/easyrpg-app-top|bottom`, 640×480 RGBA8888) instead of touching DRM itself: the bridge is stopped right before a game starts so `mkxp-z` can take the master, and restarted when the game exits — which is also why the bottom panel stays black while a game runs. Shelf icons still launch games directly, so the launcher is purely additive.
- **Native shelf icon + idempotent install/uninstall** — `install.sh` merges `[rpgss]` into `systems.conf` byte-preservingly, maps `icons.rpgss` in the active theme json (`shelf-icon.py`) and creates RTP folders on both cards. `uninstall.sh` reverses the registration and removes the app while keeping games, saves and covers.
- **No compiler needed at install time** — helpers are pure Python 3 + ctypes (no pip packages).

### Supported devices

- **Anbernic RG DS Plus** — verified on real hardware with BananaOS 0.8.1 (shelf launch, zipped VX Ace game, folder XP game, covers, F + Start force-quit).
- **Anbernic RG DS** — same aarch64 store package and install flow; not individually verified on real hardware, reports are welcome.

## Install on BananaOS

On **RG DS / RG DS Plus** (BananaOS 0.8.1):

1. Download the [v0.2.11 ZIP](https://github.com/xboo1985/PocketRM/releases/download/v0.2.11/PocketRM-v0.2.11-BananaOS-aarch64.zip).
2. Extract it into the **`/data/store` folder** of the first card. The ZIP root holds `apps/` and `tiles/` directly — no `store/` wrapper and no `roms/ports/` entries.
3. Open the **PocketRM** tile once — `launch.sh` registers the app on first start. You can also run `sh /data/store/apps/pocketrm/install.sh` manually.
4. Put your own RPG Maker XP / VX / VX Ace game **folders** (with `Game.ini` / `Game.rgss3a` / `Game.rgss2a` / `Game.rgssad`) or `.zip` packs into `roms/rpgss/` on either card. The ZIP contains no commercial games.
5. If a game needs the RPG Maker RTP, download and extract the RTP pack(s) yourself — see [RTP packs](#rtp-packs-optional).

Games are detected from `Library=` in `Game.ini` (`RGSS1xx` → XP, `RGSS2xx` → VX, `RGSS3xx` → VX Ace) or, without `Game.ini`, from `Game.rgss3a` / `Game.rgss2a` / `Game.rgssad`. RTP material goes in `roms/rpgss/_rtp/{XP,VX,VXAce}/` on either card; RTP is **not** included in the app package.

## RTP packs (optional)

The RPG Maker runtime packages are big (XP 20 MB, VX 39 MB, VX Ace 193 MB — ~250 MB in total, mostly PNG/OGG that do not compress further), so PocketRM does not ship them inside the app ZIP. **Download the pack(s) you need and extract them yourself.** Games that rely on RTP assets without them fail at startup with `No such file or directory - Graphics/Titles1/Fountain` (for example).

Release assets (official KADOKAWA/Enterbrain RTP, repacked unmodified):

| Asset | Engine | Extracted size | Extract to |
|---|---|---|---|
| `PocketRM-RTP-XP.zip` | RPG Maker XP (RGSS1) | 20.3 MB | `roms/rpgss/_rtp/XP/` |
| `PocketRM-RTP-VX.zip` | RPG Maker VX (RGSS2) | 39.0 MB | `roms/rpgss/_rtp/VX/` |
| `PocketRM-RTP-VXAce.zip` | RPG Maker VX Ace (RGSS3) | 193.2 MB | `roms/rpgss/_rtp/VXAce/` |

Pick the card you want the RTP on (SD2 or `/data`), extract the ZIPs there so the layout is:

```
<card>/roms/rpgss/_rtp/
├── XP/     {Graphics, Audio}
├── VX/     {Graphics, Audio, Fonts}
└── VXAce/  {Graphics, Audio, Fonts}
```

`_rtp/VXAce/Graphics/Titles1/Fountain.png` existing is a quick check that VX Ace is in place. Both cards are searched (`v0.2.11`).

Convenience: instead of extracting by hand you may drop `PocketRM-RTP-XP.zip` / `-VX.zip` / `-VXAce.zip` into `<card>/roms/rpgss/`. `launch-game.sh` then unpacks them into `<card>/roms/rpgss/_rtp/<ENG>/` on the next game start and remembers the source ZIP via `<card>/roms/rpgss/_rtp/.<ENG>.zip-stamp`, so it only happens once. The ZIP file names must match exactly.

You can also fetch them directly from KADOKAWA: `xp_rtp104e.exe`, `vx_rtp102e.zip`, `RPGVXAce_RTP.zip` under `https://dl.komodo.jp/rpgmakerweb/run-time-packages/` — the two installers are Inno Setup archives and need `innoextract`; the folder layout inside must still be `XP/`, `VX/`, `VXAce/` under `_rtp/`.

## Controls

| Button | In game |
|---|---|
| A | Confirm |
| B | Cancel / open menu |
| Y | Dash (Shift) |
| X | Extra key (X key) |
| L / R | Page up / down |
| D-pad | Directions |
| **F + Start** | Force quit and return to the shelf |

## Notes

- **Covers** — existing `media/box/<stem>.png` files are never overwritten by the background scan. To regenerate one with the current title-screen extractor, run `python3 /data/store/apps/pocketrm/bin/auto-cover.py --force` (add `--dry-run` to only list games). The game needs a readable `System` data file and a title image under `Graphics/Titles*`; otherwise no cover is produced.
- **Uninstall** — `sh /data/store/apps/pocketrm/uninstall.sh` restores `systems.conf`, `settings.conf` and the theme icon mapping, then removes the tile and app files. Games, saves, caches and covers in `roms/rpgss/` are kept. Logs go to `/data/roms/rpgss/.pocketrm-cache/`.
- **Performance** — the `[rpgss]` system uses `perf = balanced`. Heavy VX Ace titles are tight on 1 GB RAM.
- **v0.2 does not ship** an in-app dual-screen picker, a settings panel or 7z/squashfs support; the game runs on the top screen and `.zip` is the only archive format.
- **Build record** — toolchain, meson options, local patches and the runtime DT_NEEDED list are in [BUILD.md](BUILD.md); engine version and pinned runtime hash are in Release notes and the table below.

### Pinned runtime

| Field | Value |
|---|---|
| Engine | mkxp-z 2.4.2 (commit `a8f9d9ee`, GLES backend) |
| Embedded Ruby | 3.1.3p185 |
| Runtime binary | `runtime/mkxp-z`, 19,423,928 bytes |
| Runtime SHA256 | `7ac59ff38778d3da3fcd01a2c6703c438dbb700f06b7dee39dbe4f43f5ae964c` |
| Private libs | 11 SONAME `.so` files in `runtime/lib/` (physfs, ogg, vorbis, vorbisfile, freetype, pixman, uchardet, libffi, png16, brotlidec, brotlicommon) |
| System libraries (provided by the device) | SDL2 2.32 (dual-screen patched), SDL2_image 2.0.8, glibc / libm / libgcc_s / libstdc++ / zlib / ALSA |

## Repository layout

```
PocketRM/
├── README.md / README.zh-CN.md   # this file (EN / ZH)
├── CHANGELOG.md                  # release history
├── BUILD.md                      # cross-build record
├── THIRD_PARTY_NOTICES.md        # third-party components and licenses
├── LICENSE-PocketRM.md           # adaptation-layer MIT license
├── assets/                       # logo and README badges
├── packaging/                    # v0.2 store-app packaging layer
│   ├── build-package.sh          # assemble apps/ + tiles/, zip, SHA256SUMS
│   ├── install-package.sh        # convenience manual installer at ZIP root
│   ├── app/
│   │   ├── launch.sh / launch-game.sh / install.sh / uninstall.sh
│   │   ├── bin/merge-systems.py  # [rpgss] section merge / remove
│   │   ├── bin/auto-cover.py     # extract title-screen covers for missing games
│   │   ├── bin/shelf-icon.py     # theme icon mapping install / restore
│   │   ├── bin/unpack-game.py    # locate and flatten nested zip contents
│   │   └── patches/              # global Ruby patches
│   └── tiles/PocketRM.sh         # store tile wrapper
├── engine/                       # mkxp-z upstream snapshot (git archive)
├── porting/                      # v0.1.1 Ports layout (historical)
├── build/                        # cross-build configuration
└── patches/                      # upstream source patches
```

## Build / package

Host: x86_64 Linux cross-compiling to aarch64; full toolchain and local changes are in [BUILD.md](BUILD.md).

```bash
# 1. Toolchain and sysroot: see BUILD.md
cd build && bash reproduce.sh          # artifact: build-arm64/mkxp-z.aarch64

# 2. Package with the built runtime
POCKETRM_RUNTIME_DIR=/path/to/runtime sh packaging/build-package.sh
# or reuse the runtime from a v0.1.1-style port ZIP:
POCKETRM_RUNTIME_ZIP=/path/to/PocketRM-aarch64-port.zip sh packaging/build-package.sh
# artifact: dist/PocketRM-v<VER>-BananaOS-aarch64.zip
```

Scripts use **LF line endings** (enforced by `.gitattributes`).

## Credits and sources

PocketRM's adaptation layer (`packaging/`, `build/`, `patches/`) is **MIT** (see [LICENSE-PocketRM.md](LICENSE-PocketRM.md)). The engine is [mkxp-z](https://github.com/mkxp-z/mkxp-z) under **GPLv2+** (`engine/COPYING`); bundled components and their upstream URLs are listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). This repository ships only runtime, scripts and build configuration — no game ROM, save or log.