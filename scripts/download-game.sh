#!/bin/bash
# Download a Windows Steam depot onto this Mac.
# Usage: STEAM_USER=account ./scripts/download-game.sh APPID INSTALL_DIR
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib.sh
source "$ROOT/scripts/lib.sh"

[ "$#" -eq 2 ] || die "usage: $0 APPID INSTALL_DIR"
APP_ID="$1"
INSTALL_DIR="$2"
require_steam_user
STEAMCMD_BIN="$(find_steamcmd)"

mkdir -p "$INSTALL_DIR"
info "Downloading Windows app $APP_ID into $INSTALL_DIR"
info "If SteamCMD asks for a password or Steam Guard, approve it now."

"$STEAMCMD_BIN" \
  +@sSteamCmdForcePlatformType windows \
  +force_install_dir "$INSTALL_DIR" \
  +login "$STEAM_USER" \
  +app_update "$APP_ID" validate \
  +quit

[ -f "$INSTALL_DIR/steamapps/appmanifest_${APP_ID}.acf" ] || die "download finished without steamapps/appmanifest_${APP_ID}.acf"
info "Download complete: $INSTALL_DIR"
