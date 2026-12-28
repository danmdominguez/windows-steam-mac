#!/bin/bash
# Open the patched Mac Soldat launcher.
set -euo pipefail

INSTALL_DIR="${INSTALL_DIR:-$HOME/Games/Soldat}"
APP="$INSTALL_DIR/soldatlauncher.app"
if [ ! -d "$APP" ]; then
  echo "error: $APP is missing. Run soldat/install.sh first." >&2
  exit 1
fi
open "$APP"
