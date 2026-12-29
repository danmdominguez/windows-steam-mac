#!/bin/bash
# Install the Mac tools this repo needs, including Wine Stable.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib.sh
source "$ROOT/scripts/lib.sh"

[ "$(uname -s)" = Darwin ] || die "this repo is for macOS"
[ "$(uname -m)" = arm64 ] || info "these notes were tested on Apple Silicon; Intel Macs are untested"

need_cmd curl
need_cmd tar
need_cmd xattr
if ! command -v python3 >/dev/null 2>&1 || ! python3 -c 'import sys' >/dev/null 2>&1; then
  die "python3 is required. Install Apple Command Line Tools with: xcode-select --install"
fi

ensure_homebrew

if ! /usr/bin/pgrep -q oahd; then
  info "Installing Rosetta 2"
  softwareupdate --install-rosetta --agree-to-license
fi

if ! command -v 7z >/dev/null 2>&1 && ! command -v 7zz >/dev/null 2>&1; then
  info "Installing p7zip"
  brew install p7zip
fi

if ! command -v innoextract >/dev/null 2>&1; then
  info "Installing innoextract"
  brew install innoextract
fi

"$ROOT/scripts/install-wine.sh"

WINE_BIN="$(find_wine)"
clear_quarantine "$(resolve_wine_app)"
info "Wine: $WINE_BIN"
"$WINE_BIN" --version

if [ "${SKIP_STEAMCMD:-0}" = 1 ]; then
  info "Wine setup complete. Skipped SteamCMD."
  exit 0
fi
STEAMCMD_DIR="${STEAMCMD_DIR:-$HOME/SteamCMD}"
if [ ! -x "$STEAMCMD_DIR/steamcmd.sh" ]; then
  info "Installing SteamCMD into $STEAMCMD_DIR"
  mkdir -p "$STEAMCMD_DIR"
  curl -sqL "https://client-update.steamstatic.com/installer/steamcmd_osx.tar.gz" | tar zxvf - -C "$STEAMCMD_DIR"
fi
info "SteamCMD: $STEAMCMD_DIR/steamcmd.sh"

info "Next: export STEAM_USER=your_steam_account"
info "Then run the install script for the game, from Terminal.app the first time SteamCMD asks for a password."
