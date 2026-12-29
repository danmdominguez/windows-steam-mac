# Intravenous on Mac

Intravenous is a Windows Love2D game, Steam app `1486630`. Mac Steam will not download that Windows depot. These steps put the Windows files on disk, replace the Steam API with Goldberg, patch OpenGL, and launch with Wine.

## Install

Run `./scripts/setup-mac.sh` first if Wine Stable or SteamCMD is missing.

```bash
export STEAM_USER=your_steam_account
./games/intravenous/install.sh
```

The install script does all of this:

1. Download the Windows depot into `~/Games/Intravenous` if `intravenous.exe` is missing.
2. Save the original `steam_api64.dll` to `_steam_api_backup/steam_api64.dll.original`.
3. Copy Goldberg `steam_api64.dll` over the game DLL.
4. Write `steam_settings/` with the app ID, Goldberg user config, and `steam_interfaces.txt` generated from the original DLL.
5. Save `love.dll.original` and patch `love.dll` so Wine can create an OpenGL core context on macOS.
6. Download subscribed Workshop items and install them.

If the Windows files are already in another folder:

```bash
INSTALL_DIR="/path/to/Intravenous" ./games/intravenous/install.sh
```

## Launch

```bash
./games/intravenous/launch.sh
```

Launch from the game folder. The launch script does that.

## Why the extra fixes are required

### Goldberg

The Windows build loads `steam_api64.dll` and expects a Windows Steam client. Goldberg supplies that API locally. This setup does not install Windows Steam.

### OpenGL / `love.dll`

macOS only grants OpenGL 3.2+ core contexts when the forward-compatible flag is set. This Love2D build requests a core profile and leaves that flag off. Wine then falls back to OpenGL 2.1, and Intravenous exits with:

```text
GLSL 3 shaders are not supported on this system!
```

`scripts/patch-love2d-opengl.py` changes only that flag write in this game's `love.dll`. It refuses to patch a different `love.dll`.

### Workshop

Subscribe in Mac Steam or on the Workshop website first. Mac Steam usually will not download Workshop files for a Windows game that is not in the Mac library. `scripts/workshop-sync.sh` asks SteamCMD for the subscription list, downloads each item, then installs it in both places Intravenous can load:

- `steam_settings/mods/<itemid>/` for Goldberg
- `mods/<title>/files/` for the game's local mods folder

Goldberg also needs a preview image. Without it, Intravenous can crash with:

```text
Could not decode file '<itemid>' to ImageData: unsupported file format
```

The sync script downloads each Workshop preview into `steam_settings/mod_images/<itemid>/preview.png` and writes `preview_filename` in `steam_settings/mods.json`.

Quit and relaunch after a Workshop sync.

## Repair

`app_update validate` restores the original Steam DLL and `love.dll`. Run `./games/intravenous/install.sh` again after a validate.
