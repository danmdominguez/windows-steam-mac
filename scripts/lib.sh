#!/bin/bash
# Shared helpers for the macOS install and launch scripts.

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
CACHE_DIR="${CACHE_DIR:-$HOME/.cache/windows-steam-mac}"
OLD_CACHE_DIR="$HOME/.cache/play-windows-steam-games-on-mac"
if [ ! -d "$CACHE_DIR" ] && [ -d "$OLD_CACHE_DIR" ]; then
  CACHE_DIR="$OLD_CACHE_DIR"
fi
GAME_ROOT="${GAME_ROOT:-$HOME/Games}"
STEAMCMD="${STEAMCMD:-}"
STEAM_USER="${STEAM_USER:-}"
WINEPREFIX="${WINEPREFIX:-$HOME/.wine}"
GBE_RELEASE="${GBE_RELEASE:-release-2026_09_27}"
GBE_ARCHIVE="${GBE_ARCHIVE:-emu-win-release-vs22.7z}"
METALVULKAN_TAG="${METALVULKAN_TAG:-v14.0}"

die() { echo "error: $*" >&2; exit 1; }
info() { echo "==> $*"; }

need_cmd() {
  command -v "$1" >/dev/null 2>&1 || die "missing command: $1"
}

ensure_homebrew_path() {
  if command -v brew >/dev/null 2>&1; then
    return 0
  fi
  local brew_bin
  for brew_bin in /opt/homebrew/bin/brew /usr/local/bin/brew; do
    if [ -x "$brew_bin" ]; then
      eval "$("$brew_bin" shellenv)"
      return 0
    fi
  done
  return 1
}

ensure_homebrew() {
  if ensure_homebrew_path; then
    return 0
  fi
  die "Homebrew is required. Install it from https://brew.sh, then run this script again:
  /bin/bash -c \"\$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)\""
}

clear_quarantine() {
  local target="$1"
  [ -e "$target" ] || return 0
  xattr -dr com.apple.quarantine "$target" >/dev/null 2>&1 || true
}

find_steamcmd() {
  if [ -n "$STEAMCMD" ] && [ -x "$STEAMCMD" ]; then
    echo "$STEAMCMD"
    return
  fi
  local candidate
  for candidate in \
    "$HOME/SteamCMD/steamcmd.sh" \
    "$HOME/Steam/steamcmd.sh" \
    "$HOME/steamcmd/steamcmd.sh"
  do
    if [ -x "$candidate" ]; then
      echo "$candidate"
      return
    fi
  done
  die "SteamCMD not found. Run scripts/setup-mac.sh, or set STEAMCMD to steamcmd.sh"
}

wine_app_candidates() {
  if [ -n "${WINE_APP:-}" ]; then
    echo "$WINE_APP"
  fi
  echo "/Applications/Wine Stable.app"
  echo "$HOME/Applications/Wine Stable.app"
}

find_wine_optional() {
  if [ -n "${WINE:-}" ] && [ -x "$WINE" ]; then
    echo "$WINE"
    return 0
  fi
  local app candidate
  while IFS= read -r app; do
    candidate="$app/Contents/Resources/wine/bin/wine"
    if [ -x "$candidate" ]; then
      echo "$candidate"
      return 0
    fi
  done < <(wine_app_candidates)
  if command -v wine >/dev/null 2>&1; then
    command -v wine
    return 0
  fi
  return 1
}

find_wine() {
  local wine_bin
  if wine_bin="$(find_wine_optional)"; then
    echo "$wine_bin"
    return 0
  fi
  die "Wine Stable not found. Run scripts/setup-mac.sh, or set WINE to the wine binary"
}

resolve_wine_app() {
  local wine_bin app
  wine_bin="$(find_wine)"
  app="$(cd "$(dirname "$wine_bin")/../../../.." && pwd)"
  if [ -d "$app/Contents/Resources/wine" ]; then
    echo "$app"
    return
  fi
  echo "${WINE_APP:-/Applications/Wine Stable.app}"
}

wine_lib_dir() {
  local wine_bin="$1"
  local wine_root
  wine_root="$(cd "$(dirname "$wine_bin")/.." && pwd)"
  echo "$wine_root/lib"
}

metalvulkan_dir() {
  local wine_bin="$1"
  echo "$(wine_lib_dir "$wine_bin")/wine/x86_64-unix/metalvulkan"
}

require_steam_user() {
  [ -n "$STEAM_USER" ] || die "set STEAM_USER to your Steam account name, then run this again in Terminal.app"
}

win_path() {
  python3 - "$1" <<'PY'
import sys
from pathlib import Path
p = Path(sys.argv[1]).expanduser().resolve()
print("Z:" + str(p).replace("/", "\\"))
PY
}

gbe_root() {
  echo "$CACHE_DIR/gbe_fork/extract/release"
}

ensure_goldberg() {
  local root
  root="$(gbe_root)"
  if [ -f "$root/regular/x64/steam_api64.dll" ] && [ -f "$root/steamclient_experimental/steamclient_loader_x64.exe" ]; then
    return
  fi
  "$REPO_ROOT/scripts/fetch-goldberg.sh"
}

ensure_steamcmd() {
  find_steamcmd >/dev/null
}

# Keep WINE_APP aligned with the Wine the scripts will actually run.
if wine_bin_now="$(find_wine_optional)"; then
  WINE_APP="$(resolve_wine_app)"
else
  WINE_APP="${WINE_APP:-/Applications/Wine Stable.app}"
fi
