#!/bin/bash
# Check and install the Mac tools this repo needs, except Wine itself.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib.sh
source "$ROOT/scripts/lib.sh"

[ "$(uname -s)" = Darwin ] || die "this repo is for macOS"
[ "$(uname -m)" = arm64 ] || info "these notes were tested on Apple Silicon; Intel Macs are untested"

if ! /usr/bin/pgrep -q oahd; then
  info "Installing Rosetta 2"
  softwareupdate --install-rosetta --agree-to-license
fi

need_cmd curl
need_cmd python3
need_cmd tar

if ! command -v 7z >/dev/null 2>&1 && ! command -v 7zz >/dev/null 2>&1; then
  if command -v brew >/dev/null 2>&1; then
    info "Installing p7zip"
    brew install p7zip
  else
    die "install 7-Zip (brew install p7zip) so Goldberg's .7z archive can be extracted"
  fi
fi

WINE_BIN="$(find_wine)"
info "Wine: $WINE_BIN"
"$WINE_BIN" --version

STEAMCMD_DIR="${STEAMCMD_DIR:-$HOME/SteamCMD}"
if [ ! -x "$STEAMCMD_DIR/steamcmd.sh" ]; then
  info "Installing SteamCMD into $STEAMCMD_DIR"
  mkdir -p "$STEAMCMD_DIR"
  curl -sqL "https://client-update.steamstatic.com/installer/steamcmd_osx.tar.gz" | tar zxvf - -C "$STEAMCMD_DIR"
fi
info "SteamCMD: $STEAMCMD_DIR/steamcmd.sh"

info "Next: export STEAM_USER=your_steam_account"
info "Then run the install script for the game, from Terminal.app the first time SteamCMD asks for a password."
