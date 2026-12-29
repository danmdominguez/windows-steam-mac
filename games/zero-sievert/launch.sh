#!/bin/bash
# Launch ZERO Sievert under Wine Stable with Goldberg and MetalVulkan's MoltenVK.
# Do not wrap this in nohup: macOS strips DYLD_LIBRARY_PATH from protected
# system binaries, Wine then loads MoltenVK 1.4.1, and DXVK skips the GPU.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
# shellcheck source=../../scripts/lib.sh
source "$ROOT/scripts/lib.sh"

INSTALL_DIR="${INSTALL_DIR:-$GAME_ROOT/ZERO Sievert}"
[ -f "$INSTALL_DIR/ZERO Sievert.exe" ] || die "ZERO Sievert.exe missing in $INSTALL_DIR"

EXE="ZERO Sievert.exe"
WORKDIR="$INSTALL_DIR"
# ZS+ patches the VM build. Launch that exe when the patch signature is present.
if [ -f "$INSTALL_DIR/VM/data.win" ] && python3 - "$INSTALL_DIR/VM/data.win" <<'PY'
import sys
from pathlib import Path
data = Path(sys.argv[1]).read_bytes()
sys.exit(0 if b"zsmp_game_signature" in data else 1)
PY
then
  EXE="ZERO Sievert.exe"
  WORKDIR="$INSTALL_DIR/VM"
fi

# GameMaker's Steamworks extension deletes steam_appid.txt on launch.
printf '%s\n' "1782120" > "$INSTALL_DIR/steam_appid.txt"
printf '%s\n' "1782120" > "$WORKDIR/steam_appid.txt"

WINE_BIN="$(find_wine)"
clear_quarantine "$(resolve_wine_app)"
MVK_DIR="$(metalvulkan_dir "$WINE_BIN")"
WINE_LIB="$(wine_lib_dir "$WINE_BIN")"
[ -f "$MVK_DIR/libMoltenVK.dylib" ] || die "MetalVulkan MoltenVK missing. Run scripts/install-metalvulkan.sh"

export WINEPREFIX
export WINEDEBUG="${WINEDEBUG:--all}"
export DYLD_LIBRARY_PATH="$MVK_DIR:$WINE_LIB${DYLD_LIBRARY_PATH:+:$DYLD_LIBRARY_PATH}"
cd "$WORKDIR"
exec "$WINE_BIN" "$EXE"
