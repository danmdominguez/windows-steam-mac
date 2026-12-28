#!/bin/bash
# Replace a game's Steam API DLL with Goldberg and write steam_settings.
# Usage: ./scripts/install-goldberg.sh INSTALL_DIR APPID [RELATIVE_DLL_PATH]
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib.sh
source "$ROOT/scripts/lib.sh"

[ "$#" -ge 2 ] || die "usage: $0 INSTALL_DIR APPID [RELATIVE_DLL_PATH]"
INSTALL_DIR="$1"
APP_ID="$2"
DLL_REL="${3:-}"
ACCOUNT_NAME="${STEAM_USER:-Player}"

ensure_goldberg
WINE_BIN="$(find_wine)"
GBE="$(gbe_root)"

if [ -z "$DLL_REL" ]; then
  if [ -f "$INSTALL_DIR/steam_api64.dll" ]; then
    DLL_REL="steam_api64.dll"
  elif [ -f "$INSTALL_DIR/steam_api.dll" ]; then
    DLL_REL="steam_api.dll"
  else
    die "no steam_api64.dll or steam_api.dll in $INSTALL_DIR; pass the relative DLL path"
  fi
fi

DLL_PATH="$INSTALL_DIR/$DLL_REL"
[ -f "$DLL_PATH" ] || die "Steam DLL not found: $DLL_PATH"
DLL_DIR="$(dirname "$DLL_PATH")"
DLL_NAME="$(basename "$DLL_PATH")"

case "$DLL_NAME" in
  steam_api64.dll) ARCH=x64; GEN="$GBE/tools/generate_interfaces/generate_interfaces_x64.exe" ;;
  steam_api.dll) ARCH=x86; GEN="$GBE/tools/generate_interfaces/generate_interfaces_x86.exe" ;;
  *) die "expected steam_api64.dll or steam_api.dll, got $DLL_NAME" ;;
esac

BACKUP_DIR="$INSTALL_DIR/_steam_api_backup"
BACKUP="$BACKUP_DIR/${DLL_NAME}.original"
mkdir -p "$BACKUP_DIR"
if [ ! -f "$BACKUP" ]; then
  cp "$DLL_PATH" "$BACKUP"
  info "Saved original Steam DLL to $BACKUP"
fi

cp "$GBE/regular/$ARCH/$DLL_NAME" "$DLL_PATH"
info "Installed Goldberg $DLL_NAME"

SETTINGS="$DLL_DIR/steam_settings"
mkdir -p "$SETTINGS"
printf '%s\n' "$APP_ID" > "$SETTINGS/steam_appid.txt"
printf '%s\n' "$APP_ID" > "$INSTALL_DIR/steam_appid.txt"
cat > "$SETTINGS/configs.user.ini" <<EOF
[user::general]
account_name=${ACCOUNT_NAME}
language=english

[user::saves]
local_save_path=./gse_saves
EOF

WORKDIR="$(mktemp -d)"
cleanup() { rm -rf "$WORKDIR"; }
trap cleanup EXIT
cp "$GEN" "$WORKDIR/"
cp "$BACKUP" "$WORKDIR/$DLL_NAME"
(
  cd "$WORKDIR"
  WINEDEBUG=-all "$WINE_BIN" "$(basename "$GEN")" "$DLL_NAME"
)
[ -f "$WORKDIR/steam_interfaces.txt" ] || die "generate_interfaces did not write steam_interfaces.txt"
cp "$WORKDIR/steam_interfaces.txt" "$SETTINGS/steam_interfaces.txt"
info "Wrote $SETTINGS"
