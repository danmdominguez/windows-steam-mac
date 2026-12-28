#!/bin/bash
# Install Intravenous for Wine on macOS: Windows depot, Goldberg, OpenGL patch, Workshop.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
# shellcheck source=../../scripts/lib.sh
source "$ROOT/scripts/lib.sh"

APP_ID=1486630
INSTALL_DIR="${INSTALL_DIR:-$GAME_ROOT/Intravenous}"

if [ ! -f "$INSTALL_DIR/intravenous.exe" ]; then
  "$ROOT/scripts/download-game.sh" "$APP_ID" "$INSTALL_DIR"
fi
[ -f "$INSTALL_DIR/intravenous.exe" ] || die "intravenous.exe missing in $INSTALL_DIR"
[ -f "$INSTALL_DIR/love.dll" ] || die "love.dll missing in $INSTALL_DIR"
[ -f "$INSTALL_DIR/steam_api64.dll" ] || die "steam_api64.dll missing in $INSTALL_DIR"

"$ROOT/scripts/install-goldberg.sh" "$INSTALL_DIR" "$APP_ID" "steam_api64.dll"
python3 "$ROOT/scripts/patch-love2d-opengl.py" "$INSTALL_DIR/love.dll"

if [ -n "$STEAM_USER" ]; then
  "$ROOT/scripts/workshop-sync.sh" "$APP_ID" "$INSTALL_DIR"
else
  info "STEAM_USER is unset; skipped Workshop sync. Subscribe in Steam, then run:"
  info "  STEAM_USER=your_account $ROOT/scripts/workshop-sync.sh $APP_ID \"$INSTALL_DIR\""
fi

info "Intravenous is ready. Launch with:"
info "  $ROOT/games/intravenous/launch.sh"
