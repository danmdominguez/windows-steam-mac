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
if [ "$APP_ID" = 1782120 ]; then
  ACCOUNT_NAME=Player
fi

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

case "/$DLL_REL/" in
  *"/../"*|*"//"*|*"/./"*) die "Invalid relative DLL path: $DLL_REL" ;;
esac
BACKUP="$INSTALL_DIR/_steam_api_backup/$DLL_REL.original"
mkdir -p "$(dirname "$BACKUP")"
[ ! -L "$BACKUP" ] && [ ! -L "$DLL_PATH" ] || die "Unexpected Steam DLL symlink"
current_hash="$(shasum -a 256 < "$DLL_PATH")"
if cmp -s "$DLL_PATH" "$GBE/regular/$ARCH/$DLL_NAME" ||
   { [ -f "$BACKUP.installed" ] && [ "$(cat "$BACKUP.installed")" = "$current_hash" ]; }; then
  if [ "$APP_ID" = 1782120 ] && [ ! -e "$BACKUP" ] &&
     cmp -s "$DLL_PATH" "$GBE/regular/$ARCH/$DLL_NAME" &&
     [ -s "$DLL_DIR/steam_settings/steam_interfaces.txt" ] &&
     [ -s "$DLL_DIR/steam_settings/configs.user.ini" ] &&
     [ "$(cat "$DLL_DIR/steam_settings/steam_appid.txt" 2>/dev/null)" = "$APP_ID" ]; then
    info "Keeping configured $DLL_REL. Original backup unavailable. Restore an original DLL before upgrading."
    exit 0
  fi
  [ -s "$BACKUP" ] && ! cmp -s "$BACKUP" "$DLL_PATH" ||
    die "Missing original for $DLL_REL. Restore the original DLL from your game files."
elif ! cmp -s "$DLL_PATH" "$BACKUP"; then
  if [ -f "$BACKUP" ]; then
    previous="$(mktemp "$BACKUP.previous.XXXXXXXX")"
    cp "$BACKUP" "$previous"
  fi
  pending="$(mktemp "$BACKUP.new.XXXXXXXX")"
  cp "$DLL_PATH" "$pending"
  mv -f "$pending" "$BACKUP"
  info "Saved original Steam DLL to $BACKUP"
fi

cp "$GBE/regular/$ARCH/$DLL_NAME" "$DLL_PATH"
stamp="$(mktemp "$BACKUP.stamp.XXXXXXXX")"
shasum -a 256 < "$DLL_PATH" > "$stamp"
mv -f "$stamp" "$BACKUP.installed"
info "Installed Goldberg $DLL_NAME"

SETTINGS="$DLL_DIR/steam_settings"
mkdir -p "$SETTINGS"
printf '%s\n' "$APP_ID" > "$SETTINGS/steam_appid.txt"
printf '%s\n' "$APP_ID" > "$INSTALL_DIR/steam_appid.txt"
if [ "$APP_ID" != 1782120 ] || [ ! -e "$SETTINGS/configs.user.ini" ]; then
cat > "$SETTINGS/configs.user.ini" <<EOF
[user::general]
account_name=${ACCOUNT_NAME}
language=english

[user::saves]
local_save_path=./gse_saves
EOF
fi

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
