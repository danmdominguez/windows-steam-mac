#!/bin/bash
# Launch Forestrike under Wine Stable with Goldberg and MetalVulkan's MoltenVK.
# Wine Stable's bundled MoltenVK reports geometryShader=0, which makes DXVK skip
# the GPU. MetalVulkan's MoltenVK reports geometryShader=1. Wine still loads its
# own MoltenVK unless DYLD_LIBRARY_PATH points at MetalVulkan first.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
# shellcheck source=../../scripts/lib.sh
source "$ROOT/scripts/lib.sh"

INSTALL_DIR="${INSTALL_DIR:-$GAME_ROOT/Forestrike}"
LOADER="$INSTALL_DIR/_goldberg_loader"
[ -f "$LOADER/steamclient_loader_x64.exe" ] || die "run games/forestrike/install.sh first"
[ -f "$INSTALL_DIR/Forestrike.exe" ] || die "Forestrike.exe missing in $INSTALL_DIR"

WINE_BIN="$(find_wine)"
clear_quarantine "$(resolve_wine_app)"
MVK_DIR="$(metalvulkan_dir "$WINE_BIN")"
WINE_LIB="$(wine_lib_dir "$WINE_BIN")"
[ -f "$MVK_DIR/libMoltenVK.dylib" ] || die "MetalVulkan MoltenVK missing. Run scripts/install-metalvulkan.sh"

export WINEPREFIX
export WINEDEBUG="${WINEDEBUG:--all}"
export DYLD_LIBRARY_PATH="$MVK_DIR:$WINE_LIB${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"
cd "$LOADER"
exec "$WINE_BIN" steamclient_loader_x64.exe
