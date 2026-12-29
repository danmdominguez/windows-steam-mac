#!/bin/bash
# Install ZERO Sievert for Wine on macOS: Windows depot, Goldberg, MetalVulkan,
# Workshop mods, and the ZS+ VM patch when that Workshop item is present.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
# shellcheck source=../../scripts/lib.sh
source "$ROOT/scripts/lib.sh"

APP_ID=1782120
ZS_PLUS_ID=3825131148
INSTALL_DIR="${INSTALL_DIR:-$GAME_ROOT/ZERO Sievert}"

if [ ! -f "$INSTALL_DIR/ZERO Sievert.exe" ]; then
  "$ROOT/scripts/download-game.sh" "$APP_ID" "$INSTALL_DIR"
fi
[ -f "$INSTALL_DIR/ZERO Sievert.exe" ] || die "ZERO Sievert.exe missing in $INSTALL_DIR"
[ -f "$INSTALL_DIR/steam_api64.dll" ] || die "steam_api64.dll missing in $INSTALL_DIR"
[ -f "$INSTALL_DIR/VM/steam_api64.dll" ] || die "VM/steam_api64.dll missing in $INSTALL_DIR"

if [ -n "$STEAM_USER" ]; then
  STEAMCMD_BIN="$(find_steamcmd)"
  info "Downloading subscribed Workshop items for app $APP_ID"
  "$STEAMCMD_BIN" \
    +@sSteamCmdForcePlatformType windows \
    +force_install_dir "$INSTALL_DIR" \
    +login "$STEAM_USER" \
    +app_update "$APP_ID" \
    +quit
else
  info "STEAM_USER is unset; skipped Workshop download. Subscribe in Steam, then run:"
  info "  STEAM_USER=your_account $ROOT/games/zero-sievert/install.sh"
fi

# app_update can restore the original Steam DLLs, so Goldberg goes on after it.
"$ROOT/scripts/install-goldberg.sh" "$INSTALL_DIR" "$APP_ID" "steam_api64.dll"
"$ROOT/scripts/install-goldberg.sh" "$INSTALL_DIR" "$APP_ID" "VM/steam_api64.dll"
"$ROOT/scripts/install-metalvulkan.sh"

python3 - "$INSTALL_DIR" "$APP_ID" "$ZS_PLUS_ID" <<'PY'
import json, os, shutil, sys, urllib.request
from pathlib import Path

install_dir = Path(sys.argv[1])
app_id, zs_plus_id = sys.argv[2], sys.argv[3]
content_dir = install_dir / "steamapps" / "workshop" / "content" / app_id
mods_dir = install_dir / "Mods"
mods_dir.mkdir(parents=True, exist_ok=True)

def published_title(item_id: str) -> str:
    try:
        body = urllib.request.urlopen(
            "https://api.steampowered.com/ISteamRemoteStorage/GetPublishedFileDetails/v1/",
            data=f"itemcount=1&publishedfileids[0]={item_id}".encode(),
            timeout=20,
        ).read()
        title = json.loads(body)["response"]["publishedfiledetails"][0].get("title")
        if title:
            return title
    except Exception:
        pass
    return meta_name(item_id) or item_id

def meta_name(item_id: str) -> str:
    meta = content_dir / item_id / "meta.ini"
    if meta.exists():
        for line in meta.read_text(errors="replace").splitlines():
            if line.lower().startswith("name="):
                return line.split("=", 1)[1].strip().strip('"')
    return ""

def safe_name(title: str) -> str:
    cleaned = "".join("_" if c in '<>:"/\\|?*' else c for c in title).strip()
    return cleaned or "workshop-item"

if content_dir.is_dir():
    for src in sorted(p for p in content_dir.iterdir() if p.is_dir() and p.name.isdigit()):
        item_id = src.name
        title = published_title(item_id)
        if item_id == zs_plus_id:
            print(f"{item_id}: {title} (installed separately into the VM build)")
            continue
        # Local mods are keyed by folder name. Some scripts, including
        # Questline Enabler, look up Mods_Data by the meta.ini name.
        folder = safe_name(meta_name(item_id) or title)
        dest = mods_dir / folder
        old = mods_dir / safe_name(title)
        if old != dest and old.exists():
            shutil.rmtree(old)
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(src, dest)
        # Questline Enabler stores its loader context in a Catspeak `let`.
        # Functions in this game's Catspeak cannot see `let` variables, so
        # QLE_FindModRoot() never reads file_path and the UI override fails.
        if item_id == "3494318014":
            init_script = dest / "init.script"
            init_text = init_script.read_text(errors="replace")
            patched = init_text.replace(
                "let qle_context = QLE_GetContext()",
                "qle_context = QLE_GetContext()",
                1,
            )
            if patched == init_text:
                raise SystemExit(f"Questline Enabler init.script was missing the context lookup in {init_script}")
            init_script.write_text(patched)
            print("Patched Questline Enabler so the UI override can read its mod folder")
        print(f"{item_id}: {title} -> {dest}")
else:
    print("No Workshop content downloaded")

# Questline Enabler reads installed_mods.json without checking that it exists.
wineprefix = Path(os.environ.get("WINEPREFIX", str(Path.home() / ".wine")))
wine_user = os.environ.get("USER") or Path.home().name
save_dir = wineprefix / "drive_c/users" / wine_user / "AppData/Local/ZERO_Sievert"
save_dir.mkdir(parents=True, exist_ok=True)
installed_mods = save_dir / "installed_mods.json"
if not installed_mods.exists():
    installed_mods.write_text("[]\n")
    print(f"Wrote {installed_mods}")

# The VM build looks for Mods next to VM/ZERO Sievert.exe.
vm_mods = install_dir / "VM" / "Mods"
if vm_mods.is_symlink() or vm_mods.exists():
    if vm_mods.is_symlink() or vm_mods.is_file():
        vm_mods.unlink()
    elif vm_mods.is_dir() and not any(vm_mods.iterdir()):
        vm_mods.rmdir()
if not vm_mods.exists():
    vm_mods.symlink_to(Path("..") / "Mods")
    print(f"Linked {vm_mods} -> ../Mods")
PY

ZS_DIR="$INSTALL_DIR/steamapps/workshop/content/$APP_ID/$ZS_PLUS_ID"
if [ -d "$ZS_DIR" ]; then
  export WINE="${WINE:-$(find_wine)}"
  python3 - "$INSTALL_DIR" "$ZS_DIR" "$CACHE_DIR" <<'PY'
import os, shutil, subprocess, sys, zipfile
from pathlib import Path

install_dir = Path(sys.argv[1])
zs_dir = Path(sys.argv[2])
cache_dir = Path(sys.argv[3])
vm_data = install_dir / "VM" / "data.win"
backup = install_dir / "VM" / "data.win.zscoop_backup"
if not vm_data.is_file():
    raise SystemExit("VM/data.win missing; cannot install ZS+")

def has_patch(path: Path) -> bool:
    needle = b"zsmp_game_signature"
    with path.open("rb") as f:
        tail = b""
        while True:
            chunk = f.read(8 * 1024 * 1024)
            if not chunk:
                return False
            data = tail + chunk
            if needle in data:
                return True
            tail = data[-64:]

if has_patch(vm_data) and backup.is_file() and not has_patch(backup):
    print("ZS+ already present in VM/data.win")
else:
    if not backup.is_file() or has_patch(backup):
        if has_patch(vm_data):
            raise SystemExit("VM/data.win is patched but the backup is missing or patched")
        shutil.copy2(vm_data, backup)
        print(f"Backed up VM/data.win to {backup.name}")

    tool_dir = cache_dir / "zsplus-utmt"
    cli = next(tool_dir.rglob("UndertaleModCli.exe"), None) if tool_dir.exists() else None
    if cli is None:
        zip_path = zs_dir / "Windows" / "UTMT_CLI_v0.9.2.0-Windows.zip"
        if not zip_path.is_file():
            raise SystemExit(f"UndertaleModTool zip missing: {zip_path}")
        if tool_dir.exists():
            shutil.rmtree(tool_dir)
        tool_dir.mkdir(parents=True)
        with zipfile.ZipFile(zip_path) as zf:
            zf.extractall(tool_dir)
        cli = next(tool_dir.rglob("UndertaleModCli.exe"), None)
        if cli is None:
            raise SystemExit("UndertaleModCli.exe missing after extract")

    script = zs_dir / "patch" / "zsmp_patch_vm.csx"
    tmp = install_dir / "VM" / "data.win.zscoop_tmp"
    if tmp.exists():
        tmp.unlink()
    wine = os.environ.get("WINE")
    if not wine:
        raise SystemExit("WINE is unset")
    cmd = [wine, str(cli), "load", str(backup), "-s", str(script), "-o", str(tmp), "-f"]
    print("Patching VM/data.win with ZS+")
    log = Path("/tmp/zsplus-patch.log")
    with log.open("w") as lf:
        proc = subprocess.run(cmd, stdin=subprocess.DEVNULL, stdout=lf, stderr=subprocess.STDOUT)
    text = log.read_text(errors="replace")
    print(text[-2000:])
    if not tmp.is_file() or tmp.stat().st_size < 1024 * 1024 or not has_patch(tmp):
        if tmp.exists():
            tmp.unlink()
        raise SystemExit(f"ZS+ patch failed (exit {proc.returncode}). See {log}")
    tmp.replace(vm_data)
    print("ZS+ patched VM/data.win")

wineprefix = Path(os.environ.get("WINEPREFIX", str(Path.home() / ".wine")))
save_dir = wineprefix / "drive_c/users" / (os.environ.get("USER") or Path.home().name) / "AppData/Local/ZERO_Sievert"
save_dir.mkdir(parents=True, exist_ok=True)
fonts = zs_dir / "patch" / "fonts"
sounds = zs_dir / "patch" / "sounds"
for name in ("zscoop_clean.ttf", "zscoop_cjk.ttf", "zscoop_ja.ttf", "zscoop_ko.ttf"):
    src = fonts / name
    if src.is_file():
        shutil.copy2(src, save_dir / name)
for name in ("zscoop_horn.ogg", "zscoop_scream.ogg"):
    src = sounds / name
    if src.is_file():
        shutil.copy2(src, save_dir / name)
if sounds.is_dir():
    jb = save_dir / "zsjb"
    jb.mkdir(exist_ok=True)
    for src in sounds.glob("zsjb_*.ogg"):
        shutil.copy2(src, jb / src.name)
print(f"Copied ZS+ fonts and sounds into {save_dir}")
PY
else
  info "ZS+ Workshop item $ZS_PLUS_ID is not downloaded; skipped the VM patch"
fi

info "ZERO Sievert is ready. Launch with:"
info "  $ROOT/games/zero-sievert/launch.sh"
