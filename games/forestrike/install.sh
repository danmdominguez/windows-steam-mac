#!/bin/bash
# Install Forestrike for Wine on macOS.
# Forestrike uses SteamStub, so this keeps the original steam_api64.dll and
# launches through Goldberg's steamclient loader plus the Stub extra DLL.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
# shellcheck source=../../scripts/lib.sh
source "$ROOT/scripts/lib.sh"

APP_ID=2325920
INSTALL_DIR="${INSTALL_DIR:-$GAME_ROOT/Forestrike}"
STEAM_DLL_REL="Forestrike_Data/Plugins/x86_64/steam_api64.dll"
ACCOUNT_NAME="${STEAM_USER:-Player}"

if [ ! -f "$INSTALL_DIR/Forestrike.exe" ]; then
  "$ROOT/scripts/download-game.sh" "$APP_ID" "$INSTALL_DIR"
fi
[ -f "$INSTALL_DIR/Forestrike.exe" ] || die "Forestrike.exe missing in $INSTALL_DIR"
[ -f "$INSTALL_DIR/$STEAM_DLL_REL" ] || die "Steam DLL missing: $INSTALL_DIR/$STEAM_DLL_REL"

ensure_goldberg
"$ROOT/scripts/install-metalvulkan.sh"

STEAM_DLL="$INSTALL_DIR/$STEAM_DLL_REL"
BACKUP_DIR="$INSTALL_DIR/_steam_api_backup"
BACKUP="$BACKUP_DIR/steam_api64.dll.original"
mkdir -p "$BACKUP_DIR"
if [ ! -f "$BACKUP" ]; then
  cp "$STEAM_DLL" "$BACKUP"
fi
# SteamStub needs the original Steam API DLL. Restore it if a previous attempt replaced it.
cp "$BACKUP" "$STEAM_DLL"

LOADER="$INSTALL_DIR/_goldberg_loader"
GBE="$(gbe_root)/steamclient_experimental"
mkdir -p "$LOADER/extra_dlls" "$LOADER/steam_settings"
cp "$GBE/steamclient_loader_x64.exe" "$LOADER/"
cp "$GBE/steamclient.dll" "$LOADER/"
cp "$GBE/steamclient64.dll" "$LOADER/"
cp "$GBE/GameOverlayRenderer.dll" "$LOADER/"
cp "$GBE/GameOverlayRenderer64.dll" "$LOADER/"
cp "$GBE/extra_dlls/steamclient_extra_x64.dll" "$LOADER/extra_dlls/"
printf '%s\n' "steamclient_extra_x64.dll" > "$LOADER/extra_dlls/load_order.txt"

EXE_WIN="$(win_path "$INSTALL_DIR/Forestrike.exe")"
DIR_WIN="$(win_path "$INSTALL_DIR")"
cat > "$LOADER/ColdClientLoader.ini" <<EOF
[SteamClient]
Exe=${EXE_WIN}
ExeRunDir=${DIR_WIN}
ExeCommandLine=
AppId=${APP_ID}
SteamClientDll=steamclient.dll
SteamClient64Dll=steamclient64.dll

[Injection]
ForceInjectSteamClient=1
ForceInjectGameOverlayRenderer=1
DllsToInjectFolder=extra_dlls
IgnoreInjectionError=0
IgnoreLoaderArchDifference=0

[Persistence]
Mode=0

[Debug]
ResumeByDebugger=0
EOF

printf '%s\n' "$APP_ID" > "$LOADER/steam_settings/steam_appid.txt"
printf '%s\n' "$APP_ID" > "$INSTALL_DIR/steam_appid.txt"
cat > "$LOADER/steam_settings/configs.user.ini" <<EOF
[user::general]
account_name=${ACCOUNT_NAME}
language=english

[user::saves]
local_save_path=./gse_saves
EOF

info "Forestrike is ready. Launch with:"
info "  $ROOT/games/forestrike/launch.sh"
