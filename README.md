# PocketRM

**RPG Maker XP / VX / VX Ace runtime + port launcher for the Anbernic RG DS Plus (RGDS, aarch64 / BananaOS 0.8.1).**

![PocketRM](porting/images/PocketRM.png)

| Item | Detail |
|---|---|
| Version | **0.1.1** |
| Engine | Upstream [mkxp-z](https://github.com/mkxp-z/mkxp-z) 2.4.2 (commit `a8f9d9ee`, OpenGL ES backend) |
| Built-in runtime | Ruby 3.1.3p185; OpenAL-soft, SDL2_sound, theoraplay built-in statically |
| Target | RG DS Plus, 1024×768 dual-screen, KMSDRM only (no X11/Wayland), ALSA audio |
| Status | 🔧 First public release; cross-compiled and qemu-user dependency-verified; real-device GPU/script layer pending |

> This repository contains only the runtime, adaptation scripts and build configuration. It ships **no game ROM, save file or log**. Bring your own legitimate game.

Chinese documentation: [README.zh-CN.md](README.zh-CN.md) · [CHANGELOG.md](CHANGELOG.md) · [BUILD.md](BUILD.md)

---

## Overview

PocketRM runs RPG Maker **XP / VX / VX Ace** game folders placed on the handheld's SD card and launched from the BananaOS port menu. The engine is mkxp-z (C++ / MRI Ruby, GLES rendering). This repository adapts it for this KMSDRM-only device without X11/Wayland:

- Graphics: OpenGL ES (`SDL_OPENGL_ES_DRIVER=1`, Panfrost GLES)
- Audio: ALSA; PulseAudio / PipeWire / JACK / OSS disabled
- OpenAL and theoraplay are built-in statically to avoid pulling in `libsndio` / `libcairo` and other missing transitive dependencies
- The runtime reuses the handheld's system SDL2 (dual-screen patched build) and SDL2_image; they are not bundled

## Status

### Shipped in v0.1.1

- aarch64 cross-compile passes; under qemu-user every `DT_NEEDED` resolves, and the binary parses `mkxp.json` / `Game.ini` and reaches SDL initialization
- Port entry, single-game launcher, RGSS version detection, save-path placement, RTP and patch-layer lookup, port cover art
- aarch64 runtime port package and source archive (Release assets)

### Pending real-device validation

- The headless VM has no GPU; window creation must be verified on real KMSDRM + Panfrost GLES
- The Ruby/script layer starts after window creation and cannot be validated on the VM

### Planned (not in this release)

- Dual-screen lower panel, PySDL2 cover-wall launcher, cheat/debug panel
- Game converter, cover scraper, LAN push, save snapshot rollback

## Requirements

| Side | Requirement |
|---|---|
| Device | Anbernic RG DS Plus (RGDS), aarch64, BananaOS 0.8.1, glibc ≥ 2.35 |
| System libraries (provided by the device, not bundled) | SDL2 2.32 (dual-screen patched), SDL2_image 2.0.8, glibc / libm / libgcc_s / libstdc++ / zlib / ALSA |
| Bundled private libraries (`runtime/lib/`) | physfs, ogg, vorbis, vorbisfile, freetype, pixman, uchardet, libffi, png16, brotlidec, brotlicommon |
| Game data | Player-supplied RGSS1 / RGSS2 / RGSS3 folders; encrypted archives `Game.rgssad/.rgss2a/.rgss3a` are read directly by the engine |

## Quick start

### 1. Install the port package

Download `PocketRM-aarch64-port.zip` from the Release and extract it to the handheld's port directory, keeping the top-level `PocketRM/` folder:

```
/data/roms/ports/PocketRM/
├── PocketRM.sh                # port entry
├── gameinfo.xml
├── port.json
├── data/settings.json
├── images/PocketRM.png
├── patches/
├── scripts/
│   ├── pocketrm-run.sh        # per-game launcher
│   └── pocketrm-scan.sh       # scan recognizable games
└── runtime/
    ├── mkxp-z                 # runtime binary
    └── lib/                   # bundled private libraries
```

### 2. Place games

Games go under the following directories (SD2 preferred, falling back to SD1/internal storage):

```
/run/sd2/roms/rpgss/<category>/<game-name>/
/data/roms/rpgss/<category>/<game-name>/
```

Categories are free-form; scanning descends up to 4 levels. Detection:

1. `Library=` in `Game.ini`: `RGSS1xx` → XP, `RGSS2xx` → VX, `RGSS3xx` → VXAce
2. Without `Game.ini`: `Game.rgss3a` → VXAce, `Game.rgssad` → XP

Optional RTP packs:

```
roms/rpgss/_rtp/XP/
roms/rpgss/_rtp/VX/
roms/rpgss/_rtp/VXAce/
```

### 3. Launch and saves

- Select PocketRM from the port menu; entry log: `PocketRM/logs/pocketrm-last.log`
- Per-game saves go to `roms/savestates/rpgss/<gameID>/data/` on the same card as the game; the game folder is never written to
- Per-game runtime log: `roms/savestates/rpgss/<gameID>/logs/session.log`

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
│   ├── src/  binding/  shader/  assets/  tests/
│   └── subprojects/              # *.wrap + packagefiles patches only; subproject sources are fetched at build time
│
├── porting/                      # BananaOS adaptation layer (original scripts and config)
│   ├── PocketRM.sh               # port menu entry
│   ├── gameinfo.xml              # port entry (cover / description)
│   ├── port.json                 # port metadata (arch/aarch64, install dir, cover)
│   ├── data/settings.json       # default launcher settings
│   ├── images/PocketRM.png       # 640×480 port cover
│   ├── patches/README.txt
│   └── scripts/
│       ├── pocketrm-run.sh        # per-game launch: detect version, generate mkxp.json, place saves
│       └── pocketrm-scan.sh       # scan games under rpgss
│
├── build/                        # cross-build configuration
│   ├── cross-aarch64.txt          # meson cross file (aarch64 host, qemu exe_wrapper)
│   ├── env.sh                     # pkg-config / BASERUBY environment
│   ├── build-config.sh            # meson setup options (GLES, built-in Ruby/OpenAL/Theora, no X11/Wayland/Pulse)
│   └── reproduce.sh               # one-shot reproduce script
│
└── patches/
    ├── 0001-theora-wrap-drop-source-hash.patch
    └── README.md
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

Build options in brief:

- `gfx_backend=gles`, `cjk_fallback_font=true`, ALSA audio
- pulseaudio / pipewire / jack / oss / openssl / X11 / Wayland / libdecor / xkbcommon / dbus / ibus disabled
- `openal_system=disabled`, `theora_system=disabled` (built-in static; avoids libsndio / libcairo transitive deps)
- `sdl_system=enabled`, `sdl_image_system=enabled` (device patched SDL2 reused at runtime, not bundled)
- `ruby_system=disabled` (built-in Ruby 3.1.3)

Packaging: place the built `mkxp-z` under `porting/runtime/` and the closed-set private libraries under `porting/runtime/lib/`, then compress following the existing port package layout; keep scripts in **LF line endings**.

## Runtime behavior

### RGSS detection

`Library=` in `Game.ini` first (RGSS1xx/2xx/3xx); then `Game.rgss3a` → VXAce, `Game.rgssad` → XP.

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

## Configuration

Current fields in `porting/data/settings.json`:

| Field | Value | Note |
|---|---|---|
| `lang` | `zh_CN` | UI language (reserved) |
| `renderScale` | `native` | Render scale (reserved) |
| `smooth` | `true` | Smooth linear scaling |
| `fpsCap` | `60` | Frame-rate cap (reserved) |
| `volume` | `80` | Volume (reserved) |
| `saveBackups` | `5` | Save backup count (reserved) |
| `dsQuickBar` | `true` | Lower-screen quick bar toggle (reserved) |
| `defaultRuntime` | `mkxpz` | Default runtime |

Per-game `mkxp.json` overrides (resolution, frame rate, font substitution, RTP path) are a later stage; the launcher generates the default configuration for now.

## Troubleshooting

| Symptom | Check |
|---|---|
| Crashes on launch | `PocketRM/logs/pocketrm-last.log`; entry script permissions and LF endings; `runtime/mkxp-z` and `runtime/lib/` present |
| Black screen / `EGL_BAD_*` | `SDL_OPENGL_ES_DRIVER=1` effective; confirm a Panfrost GLES context on the device; `eglinfo` for the EGL environment |
| No audio | `SDL_AUDIODRIVER=alsa`; `/proc/asound/cards`; PulseAudio/PipeWire not taking over |
| Missing library at launch | Cross-check the DT_NEEDED list in `BUILD.md`; private libraries in `runtime/lib/`; no collision with device system libraries |
| Script error / white text / hang | `<gameID>/logs/session.log`; missing RTP, missing font, or a Windows-only API (Win32API, font installer) |
| Killed while switching graphics | VXAce heavy titles are tight on 1 GB RAM; lower the engine image cache, enable zram (later optimization) |

## Roadmap

| Phase | Deliverable | Acceptance |
|---|---|---|
| P0 Foundation | Cross-compiled mkxp-z aarch64/GLES binary; one XP game launches from CLI | Title screen, map movement, audio, A/B confirm/cancel on the top screen |
| P1 Single-screen MVP | Port entry + single-screen launch chain + save path + exit cleanup | Multiple games scanned, launch/exit, saves persisted, original folders untouched |
| P2 Dual-screen | Lower touchpad + quick bar + screen sleep | Two processes hold separate CRTCs; touchpad moves the cursor accurately; hotkeys can pause the game |
| P3 Toolchain | Converter, cover scraper, LAN push, upgrade package | Single-file archive converts and runs; upgrade keeps `data/` |
| P4 Enhancements | Cheat/debug panel, speed-up, snapshot rollback | Panel on dual screen; snapshots roll back with hash verification |

## License and third-party

- Engine mkxp-z: **GPLv2+** (`engine/COPYING`); this build does not enable the openssl option
- Adaptation-layer scripts and config (`porting/`, `build/`, `patches/`): **MIT** (`LICENSE-PocketRM.md`)
- Licenses and upstream URLs for every statically/dynamically linked component: [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)
- This release does not distribute game ROMs, saves or logs; players supply their own legitimate games.
