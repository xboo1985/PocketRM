<p align="center"><strong>English</strong> · <a href="README.zh-CN.md">简体中文</a></p>

<h1 align="center">PocketRM</h1>

<p align="center">
  <a href="assets/logo.png"><img src="assets/logo.png" width="240" alt="PocketRM icon"></a>
</p>

<p align="center">
  <a href="https://github.com/xboo1985/PocketRM/releases"><img src="assets/current-release.svg" alt="Current release"></a>
  <a href="https://github.com/xboo1985/PocketRM/releases"><img src="assets/github-downloads.svg" alt="Total GitHub release asset downloads"></a>
</p>

<p align="center">An RPG Maker XP / VX / VX Ace runtime for the Anbernic RG DS / RG DS Plus on BananaOS — drop games into <code>roms/rpgss/</code>, pick them straight from the native system shelf and play with EasyRPG-aligned controls. The store tile opens a dual-screen game-wall launcher (Chinese / English), with hold-R2 4x fast-forward in games.</p>

> **Unofficial.** PocketRM is an unofficial app for BananaOS. It is not made, endorsed or supported by the BananaOS developers, and is not affiliated with them. Support and bug reports go to this project's own [issue tracker](https://github.com/xboo1985/PocketRM/issues), not to the BananaOS project.

<p align="center"><a href="https://github.com/xboo1985/PocketRM/releases/tag/v0.3.5"><strong>v0.3.5 · Stable</strong></a> · BananaOS 0.8.x</p>

<p align="center">
  <a href="https://github.com/xboo1985/PocketRM/releases/download/v0.3.5/PocketRM-v0.3.5-BananaOS-aarch64.zip"><strong>Download ZIP · AArch64 · 18.4 MiB</strong></a> · <a href="#install-on-bananaos">Install</a> · <a href="#rtp-packs-optional">RTP packs</a> · <a href="THIRD_PARTY_NOTICES.md">Credits and sources</a>
</p>

## What this is

PocketRM runs **RPG Maker XP / VX / VX Ace** games on the Anbernic RG DS Plus. The engine is [mkxp-z](https://github.com/mkxp-z/mkxp-z) 2.4.2 (C++ / MRI Ruby 3.1.3, OpenGL ES rendering, ALSA audio), adapted for this KMSDRM-only handheld. The app follows the BananaOS store-app layout of its sibling project [easyrpg-banana](https://github.com/xboo1985/easyrpg-banana): it lives at `/data/store/apps/pocketrm/` and registers as a native system through the `[rpgss]` section of `systems.conf` — there is no Ports menu entry.

- **Native system shelf** — every game folder or `.zip` under `roms/rpgss/` is listed in the main-menu **RPG Maker** row; selecting one launches it directly. Folder games need no renaming or compression: `auto-cover.py` creates a `<name>.rgssdir` pointer file so the shelf can list the folder.
- **Title-screen auto covers (v0.2.7)** — games without a cover get one extracted from their own title screen: `auto-cover.py` reads `@title1_name` / `@title_name` from `Data/System.rvdata2` (XP: `System.rxdata` / `System.rvdata`), locates the image under `Graphics/Titles1` (VX / VX Ace) or `Graphics/Titles` (XP) in loose files or inside `Game.rgss3a` / `Game.rgss2a` / `Game.rgssad` archives, and scales it to the 320×448 `media/box/<stem>.png` shelf box. `Titles2` foreground art is overlaid at the same scale; Custom XP title art (`Graphics/Pictures/Title-BG*.png`) is the fallback. **A fourth runtime fallback was added in v0.3.1**: for games whose `$data_system.title1_name` is blank and whose title screen is drawn by scripts (e.g. BLACK SOULS), `patches/005-title-cover.rb` captures a screenshot once the title screen settles on first run, and `auto-cover.py --compose-snap` composes a standard 320×448 cover after exit. Existing formal covers are never overwritten.
- **EasyRPG-aligned controls and force-quit (v0.2.4 / v0.2.5, hotkey daemon updated)** — `launch-game.sh` exports `SDL_GAMECONTROLLERCONFIG` so the labels match EasyRPG on the same device: **A** confirm, **B** cancel/menu, **Y** dash (Shift), **X** extra key, **L/R** page, D-pad directions. While a game runs, **F + Start** (both held together) sends SIGTERM via PocketRM's own `bin/pocketrm-hotkeys.py` and returns to the shelf cleanly (exit code 0, no crash prompt). The old Game & Watch `gw-hotkeys` is no longer used, so **pressing F alone or L2 alone never quits the game** — F and L2 stay usable as in-game keys.
- **Zip cache and save placement** — `.zip` games are unpacked to a writable cache (`roms/rpgss/.pocketrm-cache/<md5>/`); the game folder itself is never written to. Saves go to `roms/savestates/rpgss/<gameID>/data/` on the same card as the game; each run writes `logs/launcher.log` (path, RGSS version, effective config, exit code, duration) and `logs/session.log` (engine output, previous run kept as `session.prev.log`).
- **Win32API fallback (v0.2.10)** — RPG Maker-era games call `Win32API.new('kernel32' / 'user32', ...)` for volume, fake fullscreen or window tricks. mkxp-z's MiniFFI raises `RuntimeError` when the DLL is missing, which happens while the game's scripts load — the game then dies before its title screen. `patches/000-win32-stub.rb` is now run through `mkxp.json` `preloadScript`, turning an unloadable library into a no-op whose `call` returns 0; libraries that do load keep the original behaviour.
- **Ruby 1.8 attribute compat (v0.2.11)** — old RGSS scripts write `attr_accessor :$book1`. Ruby 1.8 tolerated it, Ruby 3.1 raises `NameError: invalid attribute name '$book1'` while the scripts load. `patches/001-ruby18-attrs.rb` (also run via `preloadScript`) filters `$`-prefixed names out of `attr_accessor` / `attr_reader` / `attr_writer` and keeps the rest unchanged; fixes e.g. the 2005 RMXP title *黑暗圣剑传说* (`blackan`, `002:Game_Temp:58`).
- **RTP as separate optional packs (v0.2.11)** — the three official RTP sets are ~250 MB and are **not** bundled in the app ZIP (still 11.4 MiB). Download `PocketRM-RTP-XP.zip` / `PocketRM-RTP-VX.zip` / `PocketRM-RTP-VXAce.zip` from the Release assets and extract them yourself into `roms/rpgss/_rtp/{XP,VX,VXAce}/`; or drop the ZIPs into `roms/rpgss/` and `launch-game.sh` unpacks them on first launch. See [RTP packs](#rtp-packs-optional).
- **Both-card RTP search (v0.2.11)** — RTP folders found on either card (`/run/sd2/roms/rpgss/_rtp`, `/data/roms/rpgss/_rtp`) all go into `mkxp.json` `RTP` and are logged as `RTP: …` in `launcher.log`; earlier builds stopped at the first card that had `_rtp`.
- **Script compatibility fixes (v0.2.6)** — when a game ships both `Game.rgss3a` and a loose `Data/Scripts.rvdata2`, the game directory is put first in `mkxp.json` `patches` so loose compatibility scripts override the stale copy inside the archive; the game's own `mkxp.json` is merged as a base.
- **Bundled runtime** — a statically linked Ruby 3.1.3p185, OpenAL-soft, SDL2_sound and theoraplay plus 11 private SONAME libraries in `runtime/lib/`; graphics use the handheld's system SDL2 (dual-screen patched) and SDL2_image, audio uses ALSA.
- **Dual-screen game wall (v0.3.0 / enhanced in v0.3.1)** — opening the PocketRM tile from the Store shows the dual-screen launcher: a 4×2 cover wall on the **top** panel (8 games per page, D-pad to move, **L / R wrap-around page turning** between first and last page, X to cycle filter All / Card 1 / Card 2, Y for settings, A to launch, double-tap B or START to quit) and a detail page on the **bottom** panel (engine version, card, size, path, synopsis, save count and last-save time, RTP readiness, cover/cache/font/engine checks, button bar, touch support). It draws into the system's existing DRM dual-screen bridge (`/dev/shm/easyrpg-app-top|bottom`, 640×480 RGBA8888) instead of touching DRM itself: the bridge is stopped right before a game starts so `mkxp-z` can take the master, and restarted when the game exits — which is also why the bottom panel stays black while a game runs. Shelf icons still launch games directly, so the launcher is purely additive.
- **First-run language picker and bilingual UI (v0.3.1)** — inspired by EasyRPG: on first launcher open (when `settings.json` has no `language` key yet) a dual-screen language page offers **中文 / English**. The choice is saved to `language` in `settings.json` and never asked again. You can also switch anytime in **Settings row 1 (语言 / Language)** with A or Left/Right; all labels and status messages switch immediately.
- **Precise engine probe and bundled description DB (v0.3.1)** — `bin/engine_probe.py` combines `Game.ini`, RGSS archive headers and script signatures to tell RGSS1 / RGSS2 / RGSS3 apart. Synopses come from four levels: custom entries in `assets/gameinfo.json` (`games`) → curated Chinese synopses in `gameinfo.json` → a bundled **1,828-game** index library `assets/rmdb.json` (exact index match only, never fuzzy-guessed), with a source tag shown in the corner.
- **Hold R2 for 4x fast-forward (v0.3.1)** — `bin/pocketrm-hotkeys.py` listens non-exclusively to the gamepad; **holding R2** writes the speed state and `patches/004-r2-fast-forward.rb` raises `Graphics.frame_rate` to 4× with `frameskip` (release restores the original framerate; BGM pitch/tempo stay unchanged), showing a **`▶▶ 4x` badge in the top-right corner**. L2 is not involved and stays free for in-game use.
- **In-game volume OSD (v0.3.1)** — pressing the physical volume keys during gameplay triggers `patches/003-volume-osd.rb` to read `/run/banana/osd` and overlay BananaOS-style volume bars on top of the game for 2.5 seconds (`POCKETRM_VOLUME_OSD=0` disables it).
- **Hotkey daemon and multi-gamepad fixes (v0.3.1)** — pressing **F** or **L2** alone never force-quits a game; only **F + Start held together** quits cleanly back to the launcher/shelf (exit code 0, no false crash dialog). Joypad evdev nodes are discovered in numeric `eventN` order and multiple nodes are polled together (fixes picking `event10` by lexicographic order). F inside the launcher is ignored.
- **RTP and settings robustness fixes (v0.3.1)** — games and RTP folders are recognised on both Card 1 (`/data/roms/rpgss`) and Card 2 (`/run/sd2/roms/rpgss`); "empty-shell" `_rtp` directories that contain no files under `Graphics` are skipped and logged; default nearest-neighbour scaling and save auto-backup now apply even when `settings.json` does not exist yet; stale copied `.rb` patches are cleared before each launch.
- **Game compatibility and crash fixes (v0.3.1)** — extended `000-win32-stub.rb` Win32API stubs and fixed relative-path merging for per-game `mkxp.json`, fixing startup crashes in titles like Fanastasis (user32 stub) and King Exit (pure-Ruby INI read/write so default volume is not zeroed out); `002-viewport-dispose.rb` disposes leaked viewports on scene changes; launcher-to-game DRM / KMSDRM handover and return loop fixed; font registration handles singular `Font/` directories and maps common Chinese font names to a bundled fallback.
- **Native shelf icon + idempotent install/uninstall** — `install.sh` merges `[rpgss]` into `systems.conf` byte-preservingly, maps `icons.rpgss` in the active theme json (`shelf-icon.py`) and creates RTP folders on both cards. `uninstall.sh` reverses the registration and removes the app while keeping games, saves and covers.
- **No compiler needed at install time** — helpers are pure Python 3 + ctypes (no pip packages).

## Recent changes in v0.3.5 (2027-01-02)

- **Restored the 11 private runtime libraries**: official v0.3.4 ZIP shipped an empty `runtime/lib/` (missing `libphysfs`, `libfreetype`, `libpng16`, etc.), which prevented `mkxp-z` from launching games on systems without matching system copies. The broken v0.3.3 / v0.3.4 binary releases were withdrawn; please use v0.3.5.
- **Black screen with backlight root cause & fix**: 0.3.4's launcher and DRM bridge themselves work on BananaOS 0.8.3. Black screens came from orphaned `easyrpg-app-bridge` processes left behind by running-instance overwrites or uninstalls: old `uninstall.sh` / `store-remove.sh` deleted app files without stopping processes, and an orphaned bridge keeps holding DRM master on both DSI panels while pushing black frames. v0.3.5 stops leftover processes on uninstall/store removal, cleans orphaned (`PPid=1`) bridges before launcher start, and escalates TERM→KILL with verified exit and DRM-release settling on exit and on `_bail` exceptions.
- **Safer upgrades**: close PocketRM completely and uninstall the previous version before installing v0.3.5 (games, covers and saves under `roms/rpgss` are kept). Avoid overwriting/uninstalling while PocketRM is running or force power-offs (which also cause exFAT dirty mounts).
- **Persistent lightweight error logs & packaging guard**: fatal Python/C-level crashes are logged to `/data/banana/logs/pocketrm-picker.err` and bridge logs to `pocketrm-app-bridge.log` (no watchdogs or periodic stack dumps). `packaging/build-package.sh` now refuses to build a ZIP with an empty `runtime/lib/` and verifies libs are inside the produced ZIP. Verified on RG DS Plus (BananaOS 0.8.3) and with a 17/17 QEMU aarch64 test suite.

## Recent changes in v0.3.4 (2026-12-31 / 2027-01-01)

- **Launcher font switcher & custom font folders (decoupled from game fonts)** — the launcher UI now defaults to bundled **Noto Sans SC Medium** (思源黑体, SIL OFL 1.1, non-pixel) instead of the game's pixel font. New Settings items **Launcher Font** (cycle with A or ← →, applies and saves instantly, live preview line; switch back to Fusion Pixel anytime) and **Scan Fonts**. Drop `.ttf` / `.otf` files into `<card>/roms/rpgss/fonts/` on Card 1 or Card 2 (created automatically with a README); opening Settings rescans automatically. Broken fonts are rejected safely, missing saved fonts fall back to the default, and fonts lacking CJK glyphs are marked `·无中文` / `(no CJK)`. The game font-size setting is renamed **Game Font Scale** and only affects games.
- **Settings page expanded to 12 rows** — key-driven `SETTINGS_KEYS` dispatch replaces hard-coded row indices (Online RTP Install is now item 11); compact 24px row height / 28px step keeps the bottom hint/preview box clear of the key bar.
- **Launcher exit-crash & audio-leak fixes (pending post-v0.3.3 commit)** — launching any game from launcher or shelf no longer kills its own process group via the stale picker SIGTERM handler (ancestor PIDs excluded from DRM cleanup kills); leaked EasyRPG RetroArch processes holding exclusive ALSA PCM (`hw:1` via banana_eq) are reclaimed before engine startup so OpenAL no longer fails and exits 0 silently. Verified on hardware with RPG Maker VX title clean launch, audio and F+Start exit.

## Recent changes in v0.3.3 (2026-12-30 / 2026-12-31)

- **In-launcher online RTP install (Settings → Online RTP Install)** — games missing RTP no longer need manual downloads: Settings item 11 opens an install page listing the three official packs (XP / VX / VXAce, 20–193 MB GitHub Release assets) with their install state. Press A to download in a background thread (automatic mirror fallback when direct GitHub fails) → SHA256 verified → unpacked to `<card>/roms/rpgss/_rtp/<ENG>/`; effective on next game launch, no launcher restart needed. Live progress bar; B leaves the page while the download continues. Games missing RTP are guided to this entry in three places: the info page (orange text), the post-exit notice bar, and the crash attribution (`Errno::ENOENT`). Also new: `packaging/tools/auto-test.py` fully automated on-device regression tester (launch trigger → memory/log sampling → hotkey-injected exit → evidence collection) and the `028-autoshot.rb` screen-capture patch.

- **Crash attribution & memory observability (P0/P1)** — `launch-game.sh` now distinguishes kernel OOM (`137` + `dmesg Killed process <GPID>`) from menu shutdown, tags `139` as SIGSEGV and `138/140` as stray USR1/USR2, and records `dmesg-oom.txt`, `last-line.txt` (`026-crash-tracepoint.rb`), and peak `VmRSS/Shmem` from `bin/pocketrm-memwatch.py` (`logs/mem.csv`). Optional `027-bitmap-profile.rb` (`POCKETRM_MEM_PROFILE=1`) profiles large `Bitmap.new` allocations. `packaging/tools/soak-test.sh` and `packaging/tools/qemu-test.py` provide unattended soak and QEMU regression.
- **Analog stick as virtual mouse (`025-virtual-mouse.rb`)** — RPG Maker XP titles such as *魔力宝贝单机版* implement their cursor through Windows `user32` (`GetCursorPos` / `ScreenToClient` / `GetKeyState`), which `000-win32-stub.rb` had to stub to 0 on Linux — leaving the cursor stuck at `(0, 0)` and mouse clicks inert. `bin/pocketrm-hotkeys.py` now reads the RG DS Plus's **single physical stick** (`ABS_X`/`ABS_Y`, ±1800; the unpopulated `ABS_RX`/`ABS_RY` ADC channels are ignored because they drift with the real stick), integrates a 640×480 logical cursor with a deadzone and non-linear curve, and atomically publishes `enabled x y buttons` to `$POCKETRM_VMOUSE_STATE` at ~60 Hz. `025-virtual-mouse.rb` intercepts the mouse `Win32API` calls and feeds the game's existing `Mouse` module with zero game-script changes: **stick = cursor, stick press (L3/R3, either) = left click, L2 = right click, SELECT + L = toggle virtual mouse** (on by default; off restores stick-as-D-pad). Runs inside the existing hotkey daemon — no extra process, no `EVIOCGRAB`, no `uinput`.

## Recent changes in v0.3.2 (2026-12-30)

Adaptation and stability pass driven by real-hardware testing on **RG DS Plus / BananaOS 0.8.1** (RPG Maker XP title *魔力宝贝单机版*, 477 scripts) and **King Exit**:

- **Native 1024×768 top-screen rendering** — `launch-game.sh` reads the panel's native mode from KMS (`card0-DSI-2/modes`) and writes `defScreenW/H=1024×768`; for RGSS1 games on a panel larger than 640×480 it also sets `enableHires=true` and `framebufferScalingFactor=1.6` (`1024/640`). The engine renders into a real 1024×768 framebuffer and scales 640×480 logical coordinates 1.6× to fill the whole top panel — no cropping, black bars or double-scaling mismatch. Before launch it stops competing top-screen processes (`CananaFileManager menu.py`, dual-screen bridge, picker) and declares the game PID in `/run/banana/game.pid` so DRM is handed over cleanly.
- **Full gamepad function-key table** — new `bin/gen-keybindings.py` generates mkxp-z's native `keybindings.mkxp<VER>` on each launch, keeping all default bindings and adding **SELECT → Ctrl+Shift**, **START → F8**, **F (Guide) → F5** for `Input::CTRL` / `SHIFT` / `F8` / `F5`. Physical A/B/X/Y/L/R, D-pad, L3/R3, R2 4x fast-forward and F+Start quit are unchanged; verified end-to-end evdev → SDL → RGSS on real hardware.
- **Ruby 1.8 / RGSS1 script compatibility chain (`012`–`024`)** — 13 new byte-preserving `preloadScript` patches (all manipulating `$RGSS_SCRIPTS` as ASCII-8BIT so GBK / Shift_JIS bytes stay intact): bare `else` → `ensure`, Ruby 1.8 legacy syntax and invalid UTF-8 byte sequences, AST-based top-level `@ivar` and top-level `@@cvar` rewrites (Ruby 3.1 freezes top-level `self=nil`), `Thread.critical=` shim, Windows DLL / memory-hook compatibility, missing `alias update` and `Input.update` recursion fix, and `Object#id` → `object_id` alias. Offline verification: **477/477 scripts compile**, load simulation 0–398 runs with zero exceptions up to `399:Main`.
- **Performance — throttled GC (`021-gc-tune.rb`)** — rewrites the game's `004:RM内存自动清理脚本` (`GC_FREQ 1→30`, `GC_TRANSITION true→false`, incremental `GC.start(full_mark: false, immediate_sweep: false)`). Removes the ~100–160 ms full-GC stall every second under MRI Ruby 3.1 GVL; GC thread CPU dropped from 16% of one core to 0.
- **Character-creation OOM fix (`022-minimap-memfix.rb`)** — replaces `295:小地图★改~~~~~#make_all_map` to render directly into the 640×640 minimap and stop at the first non-empty tile layer, removing the 3200×3200 temporary bitmap (~82 MB including the hires twin) and 30,000 double-written blits that pushed Panfrost shmem to 461 MB and triggered the kernel OOM killer. Peak shmem **461 MB → 252 MB**; stable 193–219 MB with plenty of free RAM and intact 1024×768 visuals.
- **Comprehensive Ruby 1.8 → 3.1 audit, long-walk crash fix and faster patch chain (`023` / `024`)** — static audit of all 477 scripts (128,636 lines / 4.32 MB) across syntax, API, semantics and encoding confirms that the only truly removed APIs in use are `Object#id`, `Object#type`, `Thread.critical=` and invalid UTF-8 bytes (all covered by 012–014, 017, 020, 023); `String#each`, `String#to_a`, `Array#choice`, `Hash#index`, `Object#taint`, `File.exists?`, `URI.escape`, frozen `Symbol#to_s` mutation and block-variable shadowing have zero occurrences. `023-ruby18-object-type.rb` restores `Object#type` → `class` to fix the `nil.type` NoMethodError in `272:人物跟随:370` after ~16 minutes of walking; `024-ruby18-text-width.rb` fixes 40 `text.size*6` Chinese help-text width calculations in script 136 (non-ASCII glyphs counted as 2 half-width units). Merging the two full AST passes in 015/016 plus byte pre-filters cuts patch-chain startup time **971.5 ms → 601.9 ms (-38%)** with identical rewrite counts, **477/477 compile**, zero load-simulation exceptions through 0–398, and a real-hardware map-walk stress test peaking at 112 MB shmem with zero script errors.
- **Launcher and viewport polish** — reduced the top-screen cover caption font size in `bin/pocketrm-picker.py`; `002-viewport-dispose.rb` is now RGSS3-only so it no longer interrupts XP sprite release chains (fixes King Exit's mid-game `disposed sprite` crash).

## Launcher screenshots

All screenshots below are **real renders captured from the launcher running inside a QEMU BananaOS VM** (test game entries and auto-generated covers are shown for illustration only):

| First-run language page (top · Chinese selected) | First-run language page (top · English selected) |
|---|---|
| <img src="docs/screenshots/lang-pick-zh-top.png" alt="Language picker top, Chinese"> | <img src="docs/screenshots/lang-pick-en-top.png" alt="Language picker top, English"> |

| Language list and hints (bottom) | Chinese cover wall (top) |
|---|---|
| <img src="docs/screenshots/lang-pick-bottom.png" alt="Language picker bottom"> | <img src="docs/screenshots/grid-zh-top.png" alt="Chinese cover wall"> |

| English cover wall (top) | English game detail page (bottom) |
|---|---|
| <img src="docs/screenshots/grid-en-top.png" alt="English cover wall"> | <img src="docs/screenshots/detail-en-bottom.png" alt="English detail page"> |

| English settings · row 1 Language (bottom) | Switched back to Chinese settings (bottom) |
|---|---|
| <img src="docs/screenshots/settings-en-bottom.png" alt="English settings"> | <img src="docs/screenshots/settings-zh-bottom.png" alt="Chinese settings"> |

### Supported devices

- **Anbernic RG DS Plus** — verified on real hardware with BananaOS 0.8.1 (shelf launch, zipped VX Ace game, folder XP game, covers, F + Start force-quit).
- **Anbernic RG DS** — same aarch64 store package and install flow; not individually verified on real hardware, reports are welcome.

## Install on BananaOS

On **RG DS / RG DS Plus** (BananaOS 0.8.1):

1. Download the [v0.3.5 ZIP](https://github.com/xboo1985/PocketRM/releases/download/v0.3.5/PocketRM-v0.3.5-BananaOS-aarch64.zip) (18.4 MiB). **Upgrading from an older version:** close PocketRM and its games first, then uninstall the old version (your games, covers and saves in `roms/rpgss` are kept) before installing v0.3.5 — do not overwrite or uninstall while PocketRM is still running.
2. Extract it into the **`/data/store` folder** of the first card. The ZIP root holds `apps/` and `tiles/` directly — no `store/` wrapper and no `roms/ports/` entries.
3. After extracting by hand, running `sh /data/store/install.sh` once is recommended (sets executable bits and registers the app). Open the **PocketRM** tile to enter the dual-screen launcher (you will be asked to pick Chinese or English on first launch); individual game icons on the native **RPG Maker** shelf still launch games directly.
4. Put your own RPG Maker XP / VX / VX Ace game **folders** (with `Game.ini` / `Game.rgss3a` / `Game.rgss2a` / `Game.rgssad`) or `.zip` packs into `roms/rpgss/` on either card. The ZIP contains no commercial games.
5. If a game needs the RPG Maker RTP, download and extract the RTP pack(s) yourself — see [RTP packs](#rtp-packs-optional).

Games are detected from `Library=` in `Game.ini` (`RGSS1xx` → XP, `RGSS2xx` → VX, `RGSS3xx` → VX Ace) or, without `Game.ini`, from `Game.rgss3a` / `Game.rgss2a` / `Game.rgssad`. RTP material goes in `roms/rpgss/_rtp/{XP,VX,VXAce}/` on either card; RTP is **not** included in the app package.

## RTP packs (optional)

The RPG Maker runtime packages are big (XP 20 MB, VX 39 MB, VX Ace 193 MB — ~250 MB in total, mostly PNG/OGG that do not compress further), so PocketRM does not ship them inside the app ZIP. **Download the pack(s) you need and extract them yourself.** Games that rely on RTP assets without them fail at startup with `No such file or directory - Graphics/Titles1/Fountain` (for example).

Release assets (official KADOKAWA/Enterbrain RTP, repacked unmodified):

| Asset | Engine | Extracted size | Extract to |
|---|---|---|---|
| [`PocketRM-RTP-XP.zip`](https://github.com/xboo1985/PocketRM/releases/download/v0.2.11/PocketRM-RTP-XP.zip) | RPG Maker XP (RGSS1) | 20.3 MB | `roms/rpgss/_rtp/XP/` |
| [`PocketRM-RTP-VX.zip`](https://github.com/xboo1985/PocketRM/releases/download/v0.2.11/PocketRM-RTP-VX.zip) | RPG Maker VX (RGSS2) | 39.0 MB | `roms/rpgss/_rtp/VX/` |
| [`PocketRM-RTP-VXAce.zip`](https://github.com/xboo1985/PocketRM/releases/download/v0.2.11/PocketRM-RTP-VXAce.zip) | RPG Maker VX Ace (RGSS3) | 193.2 MB | `roms/rpgss/_rtp/VXAce/` |

Pick the card you want the RTP on (SD2 or `/data`), extract the ZIPs there so the layout is:

```
<card>/roms/rpgss/_rtp/
├── XP/     {Graphics, Audio}
├── VX/     {Graphics, Audio, Fonts}
└── VXAce/  {Graphics, Audio, Fonts}
```

`_rtp/VXAce/Graphics/Titles1/Fountain.png` existing is a quick check that VX Ace is in place. `_rtp` on both cards is searched, and empty-shell folders with no files under `Graphics` are skipped (`v0.3.1`).

Convenience: instead of extracting by hand you may drop `PocketRM-RTP-XP.zip` / `-VX.zip` / `-VXAce.zip` into `<card>/roms/rpgss/`. `launch-game.sh` then unpacks them into `<card>/roms/rpgss/_rtp/<ENG>/` on the next game start and remembers the source ZIP via `<card>/roms/rpgss/_rtp/.<ENG>.zip-stamp`, so it only happens once. The ZIP file names must match exactly.

You can also fetch them directly from KADOKAWA: `xp_rtp104e.exe`, `vx_rtp102e.zip`, `RPGVXAce_RTP.zip` under `https://dl.komodo.jp/rpgmakerweb/run-time-packages/` — the two installers are Inno Setup archives and need `innoextract`; the folder layout inside must still be `XP/`, `VX/`, `VXAce/` under `_rtp/`.

## Controls

**Inside the launcher (dual-screen game wall):**

| Button | Action |
|---|---|
| D-pad / left stick | Move cursor / navigate settings and adjust values left-right |
| L / R (shoulder) | **Wrap-around page** left / right on the game list (first and last page connected) |
| A | Launch selected game / confirm current setting |
| X | Cycle card filter (All → Card 1 → Card 2) |
| Y | Open Settings |
| B | In Settings: save and back to list. In list: **double-press within 0.6 s** to quit launcher |
| START | Quit launcher (saves settings first when in Settings) |
| F | Ignored in the launcher (prevents accidental exit); on the first-run language page only D-pad and A / START respond |
| Bottom touch | Pick/confirm language on the language page; tap settings rows or bottom button bar |

**In game:**

| Button | In game |
|---|---|
| A | Confirm |
| B | Cancel / open menu |
| Y | Dash (Shift) |
| X | Extra key (X key) |
| L / R | Page up / down |
| **R2 (hold)** | **4x fast-forward** (shows `▶▶ 4x` badge in top-right; release to return to 1x; `POCKETRM_FF=0` disables) |
| SELECT / START / F | Extra in-game function keys `Ctrl+Shift` / `F8` / `F5` (native `keybindings.mkxp<VER>` generated by `bin/gen-keybindings.py`, for scripted menus, auto-save and screenshots) |
| Volume keys | Adjust system volume and show the system volume OSD over the game |
| D-pad | Directions |
| **Stick / stick press / L2 (virtual mouse, v0.3.3)** | Move cursor / left click (L3 or R3, whichever the single stick reports) / right click (L2) for Windows-mouse games (e.g. *魔力宝贝*); **SELECT + L** toggles virtual mouse on/off (on by default; off restores stick-as-D-pad) |
| **F + Start** (both held) | Force quit and return to the shelf (single press of F or L2 never quits) |

## Notes

- **Covers** — existing `media/box/<stem>.png` files are never overwritten by the background scan. To regenerate one with the current title-screen extractor, run `python3 /data/store/apps/pocketrm/bin/auto-cover.py --force` (add `--dry-run` to only list games). The game needs a readable `System` data file and a title image under `Graphics/Titles*`; otherwise no cover is produced.
- **Uninstall** — `sh /data/store/apps/pocketrm/uninstall.sh` restores `systems.conf`, `settings.conf` and the theme icon mapping, then removes the tile and app files. Games, saves, caches and covers in `roms/rpgss/` are kept. Logs go to `/data/roms/rpgss/.pocketrm-cache/`.
- **Performance** — the `[rpgss]` system uses `perf = balanced`. Heavy VX Ace titles are tight on 1 GB RAM.
- **Archive formats and display** — game packs can be `.zip` or loose folders (7z / rar / squashfs are not supported); games render on the top screen, the dual-screen bridge hands over DRM while a game runs (bottom screen stays black) and resumes afterwards.
- **Build record** — toolchain, meson options, local patches and the runtime DT_NEEDED list are in [BUILD.md](BUILD.md); engine version and pinned runtime hash are in Release notes and the table below.

### Pinned runtime

| Field | Value |
|---|---|
| Engine | mkxp-z 2.4.2 (commit `a8f9d9ee`, GLES backend) |
| Embedded Ruby | 3.1.3p185 |
| Runtime binary | `runtime/mkxp-z`, 19,423,928 bytes |
| Runtime SHA256 | `e881856e9149762d4c4318547470b016a68bdb756581f52f812687a40ee45c0c` |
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
├── assets/                       # logo and README badges (current-release.svg)
├── docs/screenshots/             # launcher screenshots used in this README
├── packaging/                    # v0.2 store-app packaging layer
│   ├── build-package.sh          # assemble apps/ + tiles/, zip, SHA256SUMS
│   ├── install-package.sh        # convenience manual installer at ZIP root
│   ├── app/
│   │   ├── launch.sh / launch-game.sh / install.sh / uninstall.sh
│   │   ├── bin/gen-keybindings.py    # native mkxp-z gamepad keybindings table generator
│   │   ├── bin/merge-systems.py  # [rpgss] section merge / remove
│   │   ├── bin/auto-cover.py     # title-image cover extraction + gameplay snap composer
│   │   ├── bin/pocketrm-picker.py    # dual-screen launcher (ZH/EN, settings page)
│   │   ├── bin/engine_probe.py       # RGSS engine version detection
│   │   ├── bin/pocketrm-hotkeys.py   # gamepad hotkey daemon (F+Start quit, R2 4x state)
│   │   ├── bin/pkm-bridge-wrap       # launcher dual-screen bridge wrapper
│   │   ├── bin/shelf-icon.py     # theme icon mapping install / restore
│   │   ├── bin/unpack-game.py    # locate and flatten nested zip contents
│   │   ├── assets/gameinfo.json  # curated synopses + user custom overrides
│   │   ├── assets/rmdb.json      # bundled 1,828-game synopsis index library
│   │   └── patches/              # global Ruby patches (Win32API stub, volume OSD, R2 FF, title cover, etc.)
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