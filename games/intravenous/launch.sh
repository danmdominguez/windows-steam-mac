#!/bin/bash
# Launch Intravenous under Wine Stable.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
# shellcheck source=../../scripts/lib.sh
source "$ROOT/scripts/lib.sh"

INSTALL_DIR="${INSTALL_DIR:-$GAME_ROOT/Intravenous}"
[ -f "$INSTALL_DIR/intravenous.exe" ] || die "intravenous.exe missing in $INSTALL_DIR"
WINE_BIN="$(find_wine)"
clear_quarantine "$(resolve_wine_app)"
export WINEPREFIX
export WINEDEBUG="${WINEDEBUG:--all}"
cd "$INSTALL_DIR"
exec "$WINE_BIN" intravenous.exe
