# PocketRM

**RPG Maker XP / VX / VX Ace runtime for the Anbernic RG DS Plus (RGDS, aarch64 / BananaOS 0.8.1).**

![PocketRM](porting/images/PocketRM.png)

| Item | Detail |
|---|---|
| Version | **0.2.0 (planned, pending build and real-device validation)** |
| Engine | Upstream [mkxp-z](https://github.com/mkxp-z/mkxp-z) 2.4.2 (commit `a8f9d9ee`, OpenGL ES backend) |
| Built-in runtime | Ruby 3.1.3p185; OpenAL-soft, SDL2_sound, theoraplay built-in statically |
| Target | RG DS Plus, 1024×768 dual-screen, KMSDRM only (no X11/Wayland), ALSA audio |
| Form | Native BananaOS system shelf: drop games into `roms/rpgss/`, they appear in the main-menu RPG Maker row and launch directly |

> This repository contains only the runtime, adaptation scripts and build configuration. It ships **no game ROM, save file or log**. Bring your own legitimate game.

Chinese documentation: [README.zh-CN.md](README.zh-CN.md) · [CHANGELOG.md](CHANGELOG.md) · [BUILD.md](BUILD.md) · v0.2 design: [docs/DESIGN-v0.2-shelf.md](docs/DESIGN-v0.2-shelf.md)

---

## Overview

PocketRM runs RPG Maker **XP / VX / VX Ace** games placed on the handheld's card, listed directly by the
BananaOS native shelf and launched on select. The engine is mkxp-z (C++ / MRI Ruby, GLES rendering). This
repository adapts it for this KMSDRM-only device without X11/Wayland:

- Graphics: OpenGL ES (`SDL_OPENGL_ES_DRIVER=1`, Panfrost GLES)
- Audio: ALSA; PulseAudio / PipeWire / JACK / OSS disabled
- OpenAL and theoraplay are built-in statically to avoid pulling in `libsndio` / `libcairo` and other missing transitive dependencies
- The runtime reuses the handheld's system SDL2 (dual-screen patched build) and SDL2_image; they are not bundled

v0.2 follows the store-app layout of the sibling project [easyrpg-banana](https://github.com/xboo1985/easyrpg-banana):
the app lives at `/data/store/apps/pocketrm/` and registers as a native system through the `[rpgss]` section
in `systems.conf`; it no longer uses the Ports menu.

## Status

### v0.2 packaging layer (in place)

- Store layout: `apps/pocketrm/` + `tiles/` tile, extracted into `/data/store`
- System registration: the `[rpgss]` section merges safely into `systems.conf`, everything else preserved byte-for-byte; uninstall reverses it
- Shelf launch chain: `launch-game.sh %ROM%` receives the game path, unpacks zips to a writable cache, detects the version, generates `mkxp.json`, and places saves
- Auto covers: missing covers are generated in the background to `media/box/<stem>.png` (SDL2_ttf text fallback card, no pip dependencies)
- Theme icon mapping, idempotent install/uninstall, dual-card RTP directories and READMEs
- Helpers: system-section merge, zip nested unpack, theme icon, cover generation (pure Python + ctypes, no third-party deps)

### Pending real-device validation

- Whether the shelf lists game folders; how the system icon/name render under the active theme
- After selecting a shelf entry, whether the engine acquires the DRM master and reaches a graphics window
- Zip cache, save placement, RTP lookup; auto-cover title-screen rendering

### Planned (not in this release)

- In-app dual-screen picker (Python + ctypes SDL2 grid UI)
- In-game settings panel, language picker, long-press restart, 7z/squashfs support
- Cheat/debug panel, cover scraper, LAN push, save snapshot rollback

## Requirements

| Side | Requirement |
|---|---|
| Device | Anbernic RG DS Plus (RGDS), aarch64, BananaOS 0.8.1, glibc ≥ 2.35 |
| System libraries (provided by the device, not bundled) | SDL2 2.32 (dual-screen patched), SDL2_image 2.0.8, SDL2_ttf, glibc / libm / libgcc_s / libstdc++ / zlib / ALSA |
| Bundled private libraries (`runtime/lib/`) | physfs, ogg, vorbis, vorbisfile, freetype, pixman, uchardet, libffi, png16, brotlidec, brotlicommon |
| Game data | Player-supplied RGSS1 / RGSS2 / RGSS3 folders; encrypted archives `Game.rgssad/.rgss2a/.rgss3a` are read directly by the engine; `.zip` packs unpack and run |

## Quick start

### 1. Install

Extract the v0.2 store package into `/data/store` (the ZIP root holds `apps/` and `tiles/` directly, no `store/` wrapper):

```
/data/store/
├── apps/pocketrm/
│   ├── launch.sh            Store tile entry (re-register, refresh covers)
│   ├── launch-game.sh       Shelf entry: takes %ROM%, unpacks cache, detects version, launches engine
│   ├── install.sh           Idempotent system-section and theme-icon registration
│   ├── uninstall.sh         Full uninstall (games and saves kept)
│   ├── bin/                 Section merge, auto-cover, theme icon, zip unpack
│   ├── runtime/mkxp-z       Runtime binary + lib/ private libraries
│   ├── patches/             Global Ruby patches (optional)
│   └── assets/icon.png
└── tiles/PocketRM.sh        Store tile wrapper + media/box|label covers
```

Manual install: `sh /data/store/install.sh` (the Store itself does not use this script).
On first launch `install.sh` registers the `[rpgss]` system in `systems.conf`.

### 2. Place games

Games go under (SD2 preferred, falling back to internal storage):

```
/run/sd2/roms/rpgss/<game-name>/
/data/roms/rpgss/<game-name>/
```

`.zip` packs are also supported in the same folders. Detection:

1. `Library=` in `Game.ini`: `RGSS1xx` → XP, `RGSS2xx` → VX, `RGSS3xx` → VXAce
2. Without `Game.ini`: `Game.rgss3a` → VXAce, `Game.rgss2a` → VX, `Game.rgssad` → XP

Optional RTP packs:

```
roms/rpgss/_rtp/XP/
roms/rpgss/_rtp/VX/
roms/rpgss/_rtp/VXAce/
```

### 3. Launch and saves

- Select a game in the main-menu RPG Maker shelf to run; the PocketRM store tile re-registers and refreshes covers
- Per-game saves go to `roms/savestates/rpgss/<gameID>/data/` on the same card as the game; the game folder is never written to
- Per-game runtime log: `roms/savestates/rpgss/<gameID>/logs/session.log`
- Crash status: `/data/roms/rpgss/.pocketrm-exit.status`

## Repository layout

```
PocketRM/
├── README.md / README.zh-CN.md   # this file (EN / ZH)
├── CHANGELOG.md                  # release notes
├── BUILD.md                      # cross-build record (toolchain, options, local patches, artifacts)
├── THIRD_PARTY_NOTICES.md        # third-party components and licenses
├── LICENSE-PocketRM.md            # adaptation-layer MIT license
│
├── engine/                       # mkxp-z upstream snapshot (git archive)
│
├── packaging/                    # v0.2 store-app packaging layer (original scripts and config)
│   ├── build-package.sh          # Assemble apps/ + tiles/, zip, generate SHA256SUMS
│   ├── install-package.sh        # Convenience manual installer at the ZIP root
│   ├── app/
│   │   ├── launch.sh / launch-game.sh / install.sh / uninstall.sh
│   │   ├── bin/merge-systems.py  # [rpgss] section merge / remove
│   │   ├── bin/auto-cover.py     # Extract title-screen covers for missing games
│   │   ├── bin/shelf-icon.py     # Theme icon mapping install / restore
│   │   ├── bin/unpack-game.py    # Locate and flatten nested zip contents
│   │   └── patches/              # Global Ruby patches
│   └── tiles/PocketRM.sh         # Store tile wrapper
│
├── porting/                      # v0.1.1 Ports layout (historical reference, not shipped in v0.2)
├── build/                        # Cross-build configuration
└── patches/                      # Upstream source patches
```

## Build from source

Host: x86_64 Linux (Ubuntu 22.04) cross-compiling to aarch64. Full toolchain, sysroot list and local changes are in [BUILD.md](BUILD.md).

```bash
# 1. Toolchain
sudo apt install gcc-aarch64-linux-gnu g++-aarch64-linux-gnu binutils-aarch64-linux-gnu \
                 qemu-aarch64-static meson ninja-build pkg-config cmake ruby

# 2. Prepare the aarch64 sysroot (/opt/sysroot-arm64, see BUILD.md for the list)

# 3. Build
cd build
bash reproduce.sh
# artifact: build-arm64/mkxp-z.aarch64
```

Package with the built runtime:

```bash
# Option A: point at a runtime dir with mkxp-z and lib/
POCKETRM_RUNTIME_DIR=/path/to/runtime sh packaging/build-package.sh
# Option B: extract runtime/ from a v0.1.1-style port ZIP
POCKETRM_RUNTIME_ZIP=/path/to/PocketRM-aarch64-port.zip sh packaging/build-package.sh
# artifact: dist/PocketRM-v<VER>-BananaOS-aarch64.zip
```

Scripts use **LF line endings** (enforced by the repo `.gitattributes`).

## Runtime behavior

### RGSS detection

`Library=` in `Game.ini` first (RGSS1xx/2xx/3xx); then `Game.rgss3a` → VXAce, `Game.rgss2a` → VX, `Game.rgssad` → XP.

### Configuration generation

The launcher writes `mkxp.json` into the run directory (the game folder is untouched):

- Saves go through `XDG_DATA_HOME` + `dataPathOrg/dataPathApp` into `SDL_GetPrefPath`
- The patch layer directory is attached via PhysFS; a game's own `mkxp.json` is merged as the base, preserving its feel settings
- Font fallback: `wqy-microhei` / `wenquanyi micro hei` / `noto sans cjk sc`; `simhei / simsun / ms gothic` map to WenQuanYi

### Runtime environment variables

| Variable | Value | Purpose |
|---|---|---|
| `SDL_AUDIODRIVER` | `alsa` | Audio backend |
| `SDL_OPENGL_ES_DRIVER` | `1` | Force the GLES path |
| `SDL_KMSDRM_FIRST` | `DSI-2` (overridable via `BANANA_TOP`) | Select the top-screen CRTC (BananaOS SDL patch) |
| `SDL_TOUCH_MOUSE_EVENTS` | `0` | Suppress touch-to-mouse events |
| `XDG_RUNTIME_DIR` | `/run` | Runtime directory |
| `LD_LIBRARY_PATH` | `runtime/lib` | Bundled private library search path |

## Troubleshooting

| Symptom | Check |
|---|---|
| Crashes on launch | `<gameID>/logs/session.log`; script permissions and LF endings; `runtime/mkxp-z` and `runtime/lib/` present |
| Game missing from shelf | Game under `roms/rpgss/`; `[rpgss]` section in `systems.conf`; merged result in `/run/banana/systems.conf` |
| Black screen / `EGL_BAD_*` | `SDL_OPENGL_ES_DRIVER=1` effective; confirm a Panfrost GLES context on the device; `eglinfo` for the EGL environment |
| No audio | `SDL_AUDIODRIVER=alsa`; `/proc/asound/cards`; PulseAudio/PipeWire not taking over |
| Missing library at launch | Cross-check the DT_NEEDED list in `BUILD.md`; private libraries in `runtime/lib/`; no collision with device system libraries |
| Script error / white text / hang | `<gameID>/logs/session.log`; missing RTP, missing font, or a Windows-only API (Win32API, font installer) |
| Killed while switching graphics | VXAce heavy titles are tight on 1 GB RAM; lower the engine image cache, enable zram (later optimization) |

## Roadmap

| Phase | Deliverable | Acceptance |
|---|---|---|
| P0 Foundation | Cross-compiled mkxp-z aarch64/GLES binary; one XP game launches from CLI | Title screen, map movement, audio, A/B confirm/cancel on the top screen |
| P1 Shelf MVP | Store app + system registration + shelf launch chain + save path + exit cleanup | Multiple games listed in the shelf, launch/exit, saves persisted, original folders untouched |
| P2 Dual-screen | Lower touchpad + quick bar + screen sleep; in-app picker | Two processes hold separate CRTCs; touchpad moves the cursor accurately; hotkeys can pause the game |
| P3 Toolchain | Converter, cover scraper, LAN push, upgrade package | Single-file archive converts and runs; upgrade keeps `data/` |
| P4 Enhancements | Cheat/debug panel, speed-up, snapshot rollback | Panel on dual screen; snapshots roll back with hash verification |

## License and third-party

- Engine mkxp-z: **GPLv2+** (`engine/COPYING`); this build does not enable the openssl option
- Adaptation-layer scripts and config (`packaging/`, `build/`, `patches/`): **MIT** (`LICENSE-PocketRM.md`)
- Licenses and upstream URLs for every statically/dynamically linked component: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)
- This release does not distribute game ROMs, saves or logs; players supply their own legitimate games.
