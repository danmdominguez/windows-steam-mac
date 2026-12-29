#!/bin/bash
# Open the patched Mac Soldat launcher.
set -euo pipefail

GAME_ROOT="${GAME_ROOT:-$HOME/Games}"
INSTALL_DIR="${INSTALL_DIR:-$GAME_ROOT/Soldat}"
APP="$INSTALL_DIR/soldatlauncher.app"
if [ ! -d "$APP" ]; then
  echo "error: $APP is missing. Run soldat/install.sh first." >&2
  exit 1
fi
xattr -dr com.apple.quarantine "$APP" >/dev/null 2>&1 || true
if ! open "$APP"; then
  echo "error: macOS blocked $APP. Right-click the app, choose Open, then run this script again." >&2
  exit 1
fi
