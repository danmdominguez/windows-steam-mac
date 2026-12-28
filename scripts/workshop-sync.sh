#!/bin/bash
# Download subscribed Workshop items and install them into a Goldberg game folder.
# Usage: STEAM_USER=account ./scripts/workshop-sync.sh APPID INSTALL_DIR
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
# shellcheck source=lib.sh
source "$ROOT/scripts/lib.sh"

[ "$#" -eq 2 ] || die "usage: $0 APPID INSTALL_DIR"
APP_ID="$1"
INSTALL_DIR="$2"
require_steam_user
STEAMCMD_BIN="$(find_steamcmd)"
[ -d "$INSTALL_DIR" ] || die "install dir not found: $INSTALL_DIR"

STATUS_LOG="$(mktemp)"
cleanup() { rm -f "$STATUS_LOG"; }
trap cleanup EXIT

info "Checking Workshop subscriptions for app $APP_ID"
"$STEAMCMD_BIN" \
  +@sSteamCmdForcePlatformType windows \
  +force_install_dir "$INSTALL_DIR" \
  +login "$STEAM_USER" \
  +workshop_status "$APP_ID" \
  +quit | tee "$STATUS_LOG"

ITEM_IDS="$(python3 - "$STATUS_LOG" <<'PY'
import re, sys
text = open(sys.argv[1], encoding="utf-8", errors="replace").read()
ids = re.findall(r"Item (\d+) : subscribed", text)
print(" ".join(ids))
PY
)"

if [ -z "$ITEM_IDS" ]; then
  info "No subscribed Workshop items found for app $APP_ID"
  exit 0
fi

info "Subscribed items: $ITEM_IDS"
DOWNLOAD_ARGS=()
for id in $ITEM_IDS; do
  DOWNLOAD_ARGS+=(+workshop_download_item "$APP_ID" "$id")
done

"$STEAMCMD_BIN" \
  +@sSteamCmdForcePlatformType windows \
  +force_install_dir "$INSTALL_DIR" \
  +login "$STEAM_USER" \
  "${DOWNLOAD_ARGS[@]}" \
  +workshop_status "$APP_ID" \
  +quit

python3 - "$APP_ID" "$INSTALL_DIR" <<'PY'
import json, re, shutil, sys, urllib.request
from pathlib import Path

app_id, install_dir = sys.argv[1], Path(sys.argv[2])
content_dir = install_dir / "steamapps" / "workshop" / "content" / app_id
if not content_dir.is_dir():
    raise SystemExit(f"No workshop content at {content_dir}")

def published_details(item_id: str) -> dict:
    try:
        body = urllib.request.urlopen(
            "https://api.steampowered.com/ISteamRemoteStorage/GetPublishedFileDetails/v1/",
            data=f"itemcount=1&publishedfileids[0]={item_id}".encode(),
            timeout=20,
        ).read()
        return json.loads(body)["response"]["publishedfiledetails"][0]
    except Exception:
        return {}

def title_for(item_id: str, src: Path) -> str:
    meta = src / "metadata"
    if meta.exists():
        try:
            data = json.loads(meta.read_text())
            title = data.get("title")
            if title:
                return title
        except Exception:
            pass
    details = published_details(item_id)
    if details.get("title"):
        return details["title"]
    return item_id

def install_preview(item_id: str, install_dir: Path) -> str:
    details = published_details(item_id)
    preview_url = details.get("preview_url")
    if not preview_url:
        return ""
    try:
        data = urllib.request.urlopen(preview_url, timeout=20).read()
    except Exception:
        return ""
    if data.startswith(b"\x89PNG"):
        name = "preview.png"
    elif data.startswith(b"\xff\xd8"):
        name = "preview.jpg"
    else:
        return ""
    dest_dir = install_dir / "steam_settings" / "mod_images" / item_id
    dest_dir.mkdir(parents=True, exist_ok=True)
    (dest_dir / name).write_bytes(data)
    return name

def safe_name(title: str) -> str:
    cleaned = re.sub(r'[<>:"/\\|?*]', "_", title).strip()
    return cleaned or "workshop-item"

mods_json = {}
goldberg_root = install_dir / "steam_settings" / "mods"
local_mods = install_dir / "mods"

for src in sorted(p for p in content_dir.iterdir() if p.is_dir() and p.name.isdigit()):
    item_id = src.name
    title = title_for(item_id, src)
    print(f"Installing {item_id}: {title}")

    if (install_dir / "steam_settings").is_dir():
        dest = goldberg_root / item_id
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(src, dest)
        preview_filename = install_preview(item_id, install_dir)
        mods_json[item_id] = {
            "title": title,
            "primary_filename": "main.lua" if (src / "main.lua").exists() else "",
            "preview_filename": preview_filename,
            "workshop_item_url": f"https://steamcommunity.com/sharedfiles/filedetails/?id={item_id}",
        }

    if local_mods.is_dir():
        dest = local_mods / safe_name(title) / "files"
        dest.parent.mkdir(parents=True, exist_ok=True)
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(src, dest)

if mods_json:
    path = install_dir / "steam_settings" / "mods.json"
    path.write_text(json.dumps(mods_json, indent=2) + "\n")
    print(f"Wrote {path}")
PY

info "Workshop sync finished for app $APP_ID"
info "Quit and relaunch the game so it loads the new mods."
