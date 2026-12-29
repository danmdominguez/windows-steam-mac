#!/bin/bash
# Install the official Mac Soldat launcher and apply the Apple Silicon fixes.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")" && pwd)"
GAME_ROOT="${GAME_ROOT:-$HOME/Games}"
INSTALL_DIR="${INSTALL_DIR:-$GAME_ROOT/Soldat}"
CACHE_DIR="${CACHE_DIR:-$HOME/.cache/windows-steam-mac/soldat}"
DMG_URL="https://update.soldat.pl/updates/soldatlauncher-0.1.0.dmg"
WIN_URL="https://static.soldat.pl/downloads/soldat1711.zip"

die() { echo "error: $*" >&2; exit 1; }
info() { echo "==> $*"; }

need_cmd() {
  command -v "$1" >/dev/null 2>&1 || die "missing command: $1"
}

need_cmd curl
need_cmd python3
need_cmd hdiutil
need_cmd unzip
if [ "$(uname -m)" = arm64 ] && ! /usr/bin/pgrep -q oahd; then
  info "Installing Rosetta 2"
  softwareupdate --install-rosetta --agree-to-license
fi
if ! command -v innoextract >/dev/null 2>&1; then
  if [ -x /opt/homebrew/bin/brew ]; then
    eval "$(/opt/homebrew/bin/brew shellenv)"
  elif [ -x /usr/local/bin/brew ]; then
    eval "$(/usr/local/bin/brew shellenv)"
  fi
  if command -v brew >/dev/null 2>&1; then
    info "Installing innoextract"
    brew install innoextract
  fi
fi
need_cmd innoextract

mkdir -p "$CACHE_DIR" "$INSTALL_DIR"

DMG="$CACHE_DIR/soldatlauncher-0.1.0.dmg"
ZIP="$CACHE_DIR/soldat1711.zip"
if [ ! -f "$DMG" ]; then
  info "Downloading the Mac launcher"
  curl -L --fail -o "$DMG" "$DMG_URL"
fi
if [ ! -f "$ZIP" ]; then
  info "Downloading the Windows game data"
  curl -L --fail -o "$ZIP" "$WIN_URL"
fi

APP="$INSTALL_DIR/soldatlauncher.app"
if [ ! -d "$APP" ]; then
  info "Copying soldatlauncher.app"
  MOUNT=""
  OWN_MOUNT=0
  EXISTING="$(hdiutil info | awk -v dmg="$DMG" '
    $1 == "image-path" {
      current = $3
      sub("^/private", "", current)
    }
    $1 ~ /^\/dev\/disk/ && current == dmg && NF >= 3 { print $NF; exit }
  ')"
  DMG_REAL="$(python3 -c 'import os,sys; print(os.path.realpath(sys.argv[1]))' "$DMG")"
  if [ -z "$EXISTING" ]; then
    EXISTING="$(hdiutil info | awk -v dmg="$DMG_REAL" '
      $1 == "image-path" {
        current = $3
        sub("^/private", "", current)
      }
      $1 ~ /^\/dev\/disk/ && current == dmg && NF >= 3 { print $NF; exit }
    ')"
  fi
  if [ -n "$EXISTING" ] && [ -d "$EXISTING/soldatlauncher.app" ]; then
    MOUNT="$EXISTING"
  else
    MOUNT="$(mktemp -d "${TMPDIR:-/tmp}/soldat-dmg.XXXXXX")"
    hdiutil attach -nobrowse -readonly -mountpoint "$MOUNT" "$DMG" >/dev/null
    OWN_MOUNT=1
  fi
  cp -R "$MOUNT/soldatlauncher.app" "$APP"
  xattr -dr com.apple.quarantine "$APP" >/dev/null 2>&1 || true
  if [ "$OWN_MOUNT" -eq 1 ]; then
    hdiutil detach "$MOUNT" >/dev/null
    rmdir "$MOUNT"
  fi
fi

WIN_DIR="$CACHE_DIR/windows"
if [ ! -f "$WIN_DIR/extracted/app/weapons.ini" ]; then
  info "Extracting Windows maps, bots, and weapon files"
  rm -rf "$WIN_DIR"
  mkdir -p "$WIN_DIR"
  unzip -o "$ZIP" -d "$WIN_DIR" >/dev/null
  innoextract -s -d "$WIN_DIR/extracted" "$WIN_DIR/soldat1711.exe" >/dev/null
fi
WIN_APP="$WIN_DIR/extracted/app"
[ -f "$WIN_APP/weapons.ini" ] || die "Windows extract is missing weapons.ini"

RES="$APP/Contents/Resources"
MAC="$RES/Soldat Client.app/Contents/MacOS"
CLIENT_CFG="$RES/Soldat Client.app/Contents/Resources/configs/client.cfg"
[ -x "$MAC/soldat" ] || [ -x "$MAC/soldat.bin" ] || die "Mac client binary missing"
[ -f "$CLIENT_CFG" ] || die "client.cfg missing"

info "Installing server maps, bots, weapons, objects, and animations"
mkdir -p "$MAC/maps" "$MAC/bots" "$MAC/objects" "$MAC/anims" "$MAC/logs/kills"
cp -R "$WIN_APP/maps/." "$MAC/maps/"
cp -R "$WIN_APP/bots/." "$MAC/bots/"
cp -R "$WIN_APP/objects/." "$MAC/objects/"
cp -R "$WIN_APP/anims/." "$MAC/anims/"
cp "$WIN_APP/weapons.ini" "$MAC/weapons.ini"
if [ -f "$WIN_APP/weapons_realistic.ini" ]; then
  cp "$WIN_APP/weapons_realistic.ini" "$MAC/weapons_realistic.ini"
fi
cp "$ROOT/mapslist.txt" "$MAC/mapslist.txt"
cp "$ROOT/mapslist.txt" "$RES/Soldat Client.app/Contents/Resources/mapslist.txt"
cp "$ROOT/server.ini" "$MAC/server.ini"
if [ ! -f "$MAC/soldat.ini" ]; then
  cp "$ROOT/soldat.ini" "$MAC/soldat.ini"
fi
touch "$MAC/banned.txt" "$MAC/bannedhw.txt"
if [ ! -e "$MAC/soldat.smod" ]; then
  ln -s ../Resources/soldat.smod "$MAC/soldat.smod"
fi

info "Installing client and server wrappers"
if [ ! -f "$MAC/soldat.bin" ]; then
  mv "$MAC/soldat" "$MAC/soldat.bin"
fi
if [ ! -f "$MAC/soldatserver_x64.bin" ]; then
  mv "$MAC/soldatserver_x64" "$MAC/soldatserver_x64.bin"
fi
cp "$ROOT/wrappers/soldat" "$MAC/soldat"
cp "$ROOT/wrappers/soldatserver_x64" "$MAC/soldatserver_x64"
chmod +x "$MAC/soldat" "$MAC/soldatserver_x64" "$MAC/soldat.bin" "$MAC/soldatserver_x64.bin"

info "Patching the dedicated server so bots can join"
python3 "$ROOT/patch-server.py" "$MAC/soldatserver_x64.bin"

info "Setting a 1600x900 window"
python3 - "$CLIENT_CFG" <<'PY'
from pathlib import Path
import sys
path = Path(sys.argv[1])
text = path.read_text()
repls = {
    'r_screenwidth "0"': 'r_screenwidth "1600"',
    'r_screenheight "0"': 'r_screenheight "900"',
    'r_renderwidth "0"': 'r_renderwidth "1600"',
    'r_renderheight "0"': 'r_renderheight "900"',
}
for old, new in repls.items():
    text = text.replace(old, new)
path.write_text(text)
PY

info "Installing the launcher menus"
python3 "$ROOT/patch-asar.py" "$RES/app.asar" "$ROOT/config"
for name in config-bridge.js soldat-config.html soldat-config-core.js soldat-gostek-preview.js soldat-menu-visuals.js soldat-local.html soldat-multi.html; do
  cp "$ROOT/config/$name" "$RES/$name"
done
for folder in gostek-gfx weapons-gfx guns-gfx; do
  rm -rf "$RES/$folder"
  cp -R "$ROOT/config/$folder" "$RES/$folder"
done
rm -rf "$INSTALL_DIR/config"
cp -R "$ROOT/config" "$INSTALL_DIR/config"

xattr -dr com.apple.quarantine "$APP" >/dev/null 2>&1 || true
xattr -dr com.apple.quarantine "$RES/Soldat Client.app" >/dev/null 2>&1 || true

info "Soldat is ready. Launch with:"
info "  $ROOT/launch.sh"
