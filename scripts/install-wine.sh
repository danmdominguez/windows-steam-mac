#!/bin/bash
# Install Wine Stable 11.0 into /Applications, or ~/Applications if needed.
# Homebrew's wine-stable cask is disabled, so this uses the Gcenx 11.0_1 build
# that those notes were tested with.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib.sh
source "$ROOT/scripts/lib.sh"

WINE_VERSION="11.0_1"
WINE_ARCHIVE_NAME="wine-stable-${WINE_VERSION}-macos-x64.tar.xz"
WINE_URL="https://github.com/Gcenx/macOS_Wine_builds/releases/download/${WINE_VERSION}/${WINE_ARCHIVE_NAME}"
WINE_SHA256="b50dc50ec7f41d58b115a6b685d4d1315ba3c797bd3aa0f49213f2703cb82388"
WINE_CACHE="$CACHE_DIR/wine"
ARCHIVE="$WINE_CACHE/$WINE_ARCHIVE_NAME"

clear_quarantine "/Applications/Wine Stable.app"
clear_quarantine "$HOME/Applications/Wine Stable.app"

if wine_bin="$(find_wine_optional)"; then
  info "Wine already installed: $wine_bin"
  "$wine_bin" --version
  exit 0
fi

need_cmd curl
need_cmd tar
need_cmd shasum
mkdir -p "$WINE_CACHE"

if [ -f "$ARCHIVE" ]; then
  actual="$(shasum -a 256 "$ARCHIVE" | awk '{print $1}')"
  if [ "$actual" != "$WINE_SHA256" ]; then
    info "Cached Wine archive checksum mismatch; downloading again"
    rm -f "$ARCHIVE"
  fi
fi

if [ ! -f "$ARCHIVE" ]; then
  info "Downloading Wine Stable $WINE_VERSION"
  curl -fL --retry 3 -o "$ARCHIVE.partial" "$WINE_URL"
  mv "$ARCHIVE.partial" "$ARCHIVE"
fi

actual="$(shasum -a 256 "$ARCHIVE" | awk '{print $1}')"
[ "$actual" = "$WINE_SHA256" ] || die "Wine archive checksum mismatch: $actual"

EXTRACT="$(mktemp -d "${TMPDIR:-/tmp}/wine-stable.XXXXXX")"
cleanup() { rm -rf "$EXTRACT"; }
trap cleanup EXIT

info "Extracting Wine Stable"
tar -xf "$ARCHIVE" -C "$EXTRACT"
[ -d "$EXTRACT/Wine Stable.app" ] || die "Wine archive did not contain Wine Stable.app"
[ -x "$EXTRACT/Wine Stable.app/Contents/Resources/wine/bin/wine" ] || die "Wine binary missing from the extracted app"

install_app() {
  local dest_dir="$1"
  mkdir -p "$dest_dir"
  rm -rf "$dest_dir/Wine Stable.app"
  ditto "$EXTRACT/Wine Stable.app" "$dest_dir/Wine Stable.app"
}

if install_app "/Applications" 2>/dev/null && [ -x "/Applications/Wine Stable.app/Contents/Resources/wine/bin/wine" ]; then
  WINE_APP="/Applications/Wine Stable.app"
elif install_app "$HOME/Applications" && [ -x "$HOME/Applications/Wine Stable.app/Contents/Resources/wine/bin/wine" ]; then
  WINE_APP="$HOME/Applications/Wine Stable.app"
  info "Installed Wine into $WINE_APP because /Applications was not writable"
else
  die "could not install Wine Stable.app into /Applications or ~/Applications"
fi

clear_quarantine "$WINE_APP"
wine_bin="$WINE_APP/Contents/Resources/wine/bin/wine"
if ! "$wine_bin" --version; then
  die "Wine is installed at $WINE_APP but would not start. In System Settings > Privacy & Security, click Open Anyway for Wine Stable, then run this script again."
fi
info "Wine installed: $WINE_APP"
