#!/bin/bash
# Install MetalVulkan (DXVK + MoltenVK) into Wine Stable for Direct3D games.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib.sh
source "$ROOT/scripts/lib.sh"

need_cmd curl
need_cmd tar
WINE_BIN="$(find_wine)"
PKG_DIR="$CACHE_DIR/metalvulkan"
mkdir -p "$PKG_DIR"

packages=(
  "vkd3d-proton-${METALVULKAN_TAG}-x86_64"
  "dxvk-${METALVULKAN_TAG}-x86_64"
  "dxvk-${METALVULKAN_TAG}-i386"
  "moltenvk-${METALVULKAN_TAG}-universal"
  "metalvulkan-wine-${METALVULKAN_TAG}"
)

for name in "${packages[@]}"; do
  archive="$PKG_DIR/${name}.tar.zst"
  url="https://github.com/metalsharp/MetalVulkan/releases/download/${METALVULKAN_TAG}/${name}.tar.zst"
  if [ ! -d "$PKG_DIR/$name" ]; then
    if [ ! -f "$archive" ]; then
      info "Downloading $name"
      curl -fL "$url" -o "$archive"
    fi
    info "Extracting $name"
    tar -xf "$archive" -C "$PKG_DIR"
  fi
done

INSTALLER="$PKG_DIR/metalvulkan-wine-${METALVULKAN_TAG}/install-metalvulkan.sh"
[ -x "$INSTALLER" ] || die "MetalVulkan installer missing: $INSTALLER"

info "Installing MetalVulkan into $WINEPREFIX"
info "This writes into the Wine app bundle, so macOS may ask for permission."
"$INSTALLER" --wine "$WINE_APP" --prefix "$WINEPREFIX" --packages "$PKG_DIR"

MVK="$(metalvulkan_dir "$WINE_BIN")/libMoltenVK.dylib"
[ -f "$MVK" ] || die "MetalVulkan MoltenVK was not installed at $MVK"
info "MetalVulkan ready: $MVK"
