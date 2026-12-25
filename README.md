# PocketRM

**RPG Maker XP / VX / VX Ace runtime + port launcher for Anbernic RG DS Plus (RGDS, aarch64, BananaOS 0.8.1).**

- Documentation in Chinese: [README.zh-CN.md](README.zh-CN.md) · [CHANGELOG.md](CHANGELOG.md)
- Current version: **0.1.1**
- Engine: upstream [mkxp-z](https://github.com/mkxp-z/mkxp-z) 2.4.2 (GLES backend, built-in Ruby 3.1.3)
- Target device: 1024×768 dual-screen, KMSDRM only, no X11/Wayland, ALSA audio

> This repository contains only the runtime, adaptation scripts and build configuration.
> It does **not** include any game ROM, save file or log. Bring your own legitimate game.

## Layout

| Path        | Contents |
|-------------|----------|
| `engine/`   | mkxp-z upstream source (git archive snapshot; subproject sources are fetched at build time via meson wraps) |
| `porting/`  | BananaOS adaptation layer: port entry, game launcher, RGSS version detection, save path, cover art |
| `build/`    | aarch64 cross-compile meson cross file, env, build options, reproduce script |
| `patches/`  | Local patches against upstream wraps |

## Reproduce the build

See [BUILD.md](BUILD.md) and the Chinese README §3. Host: x86_64 Linux (Ubuntu 22.04) cross-compiling to aarch64.

## License

- Engine mkxp-z: **GPLv2+** (`engine/COPYING`)
- Adaptation layer (`porting/`, `build/`, `patches/`): **MIT** (`LICENSE-PocketRM.md`)
- Third-party components: see [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md)
