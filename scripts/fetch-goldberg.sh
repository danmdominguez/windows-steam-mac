#!/bin/bash
# Download and extract the Goldberg Steam emulator build used by these scripts.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib.sh
source "$ROOT/scripts/lib.sh"

need_cmd curl
mkdir -p "$CACHE_DIR/gbe_fork"
ARCHIVE="$CACHE_DIR/gbe_fork/$GBE_ARCHIVE"
URL="https://github.com/Detanup01/gbe_fork/releases/download/${GBE_RELEASE}/${GBE_ARCHIVE}"

if [ ! -f "$ARCHIVE" ]; then
  info "Downloading Goldberg $GBE_RELEASE"
  curl -fL "$URL" -o "$ARCHIVE"
fi

EXTRACT="$CACHE_DIR/gbe_fork/extract"
if [ ! -f "$EXTRACT/release/regular/x64/steam_api64.dll" ]; then
  info "Extracting $ARCHIVE"
  rm -rf "$EXTRACT"
  mkdir -p "$EXTRACT"
  if command -v 7z >/dev/null 2>&1; then
    7z x -y -o"$EXTRACT" "$ARCHIVE" >/dev/null
  elif command -v 7zz >/dev/null 2>&1; then
    7zz x -y -o"$EXTRACT" "$ARCHIVE" >/dev/null
  else
    die "7z or 7zz is required to extract $ARCHIVE"
  fi
fi

[ -f "$EXTRACT/release/regular/x64/steam_api64.dll" ] || die "Goldberg extract is missing regular/x64/steam_api64.dll"
[ -f "$EXTRACT/release/steamclient_experimental/steamclient_loader_x64.exe" ] || die "Goldberg extract is missing the steamclient loader"
info "Goldberg ready: $EXTRACT/release"
