#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
source "$ROOT/scripts/lib.sh"
need_cmd python3
INSTALL_DIR="${INSTALL_DIR:-$GAME_ROOT/ZERO Sievert}"
MVK=""
use_sikarugir=false
for arg in "$@"; do
  if [ "$arg" = "--sikarugir" ]; then
    use_sikarugir=true
  fi
done
if [ "$use_sikarugir" = true ]; then
  WINE=""
else
  WINE="$(find_wine_optional || true)"
  if [ -n "$WINE" ]; then
    MVK="$(metalvulkan_dir "$WINE")/libMoltenVK.dylib"
  fi
fi
export WINE WINEPREFIX CACHE_DIR MVK
exec python3 "$ROOT/games/zero-sievert/lib/zero_sievert.py" "$INSTALL_DIR" "$@"
