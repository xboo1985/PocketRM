#!/bin/bash
# PocketRM 交叉构建配置（在 x86_64 Linux 主机上调用）
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
ROOT="$(cd "$HERE/.." && pwd)"
cd "$ROOT"

export PKG_CONFIG_SYSROOT_DIR=/opt/sysroot-arm64
export PKG_CONFIG_LIBDIR=/opt/sysroot-arm64/usr/lib/aarch64-linux-gnu/pkgconfig:/opt/sysroot-arm64/usr/share/pkgconfig
export BASERUBY=/usr/bin/ruby
export CC=aarch64-linux-gnu-gcc
export CXX=aarch64-linux-gnu-g++

FLAGS=(
  -Dgfx_backend=gles -Dcjk_fallback_font=true
  -Dalsa=enabled -Dalsa_system=enabled
  -Dpulseaudio=disabled -Dpipewire=disabled -Djack=disabled -Doss=disabled
  -Dopenssl=disabled -Dopenal_system=disabled -Dangle=disabled
  -Dsdl_system=enabled -Dsdl_image_system=enabled
  -Dsdl_ttf_system=disabled -Dsdl_sound_system=disabled
  -Dfreetype_system=enabled -Dzlib_system=enabled -Diconv_system=enabled
  -Dogg_system=enabled -Dvorbis_system=enabled -Dtheora_system=disabled
  -Dphysfs_system=enabled -Dpixman_system=enabled -Dlibffi_system=enabled
  -Dlibyaml_system=enabled -Duchardet_system=enabled -Dxxhash_system=enabled
  -Dlibdrm_system=enabled -Druby_system=disabled
  -Dbuildtype=release
)

rm -rf build-arm64
meson setup build-arm64 engine --cross-file build/cross-aarch64.txt "${FLAGS[@]}" "$@"
