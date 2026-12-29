# ZERO Sievert on Mac

ZERO Sievert is a Windows GameMaker game, Steam app `1782120`. Mac Steam will not download that Windows depot. These steps put the Windows files on disk, replace the Steam API with Goldberg, give Wine a Direct3D 11 path that works on Apple Silicon, install Workshop mods, and apply ZS+ when that Workshop item is subscribed.

## Install

Run `./scripts/setup-mac.sh` first if Wine Stable or SteamCMD is missing.

```bash
export STEAM_USER=your_steam_account
./games/zero-sievert/install.sh
```

The install script does all of this:

1. Download the Windows depot into `~/Games/ZERO Sievert` if `ZERO Sievert.exe` is missing.
2. Save the original `steam_api64.dll` files and install Goldberg for both the main exe and the `VM` exe.
3. Install MetalVulkan into Wine Stable and `~/.wine`.
4. Download subscribed Workshop items.
5. Copy ordinary Workshop mods into `Mods/<meta.ini name>/`. ZERO Sievert keys local mods by folder name, and some scripts look that name up from `meta.ini`. ZS+ is not a normal `Mods` item. The VM build looks in `VM/Mods`, so the installer links that path to `../Mods`.
6. If ZS+ (`3825131148`) is present, back up `VM/data.win` and patch the VM build with the Windows UndertaleModTool CLI under Wine.

If the Windows files are already in another folder:

```bash
INSTALL_DIR="/path/to/ZERO Sievert" ./games/zero-sievert/install.sh
```

MetalVulkan writes into the Wine app bundle. If macOS says "Operation not permitted", allow Terminal under System Settings > Privacy & Security > App Management, then run `./games/zero-sievert/install.sh` again.

## Launch

```bash
./games/zero-sievert/launch.sh
```

Use that script every time. It points Wine at MetalVulkan's MoltenVK, then starts `ZERO Sievert.exe`. If ZS+ is installed, it starts `VM/ZERO Sievert.exe` instead.

Do not wrap the launch in `nohup`. macOS strips `DYLD_LIBRARY_PATH` from protected system binaries, Wine then loads its own MoltenVK 1.4.1, and DXVK skips the GPU because `geometryShader` is missing.

## Why the extra fixes are required

### Goldberg

The Windows build loads `steam_api64.dll` and expects a Windows Steam client. Goldberg supplies that API locally. This setup does not install Windows Steam.

### Direct3D 11

Wine's built-in Direct3D and Wine Stable's MoltenVK 1.4.1 cannot run this GameMaker build through DXVK. MetalVulkan's MoltenVK 1.4.3 reports `geometryShader=1`. A successful launch log contains:

```text
SteamAPI_Init had succeeded without errors
MoltenVK version 1.4.3
geometryShader                 : 1
D3D11InternalCreateDevice: Using feature level D3D_FEATURE_LEVEL_11_1
Init: Done!
```

The boot and menu videos can fail with `C00D36BB` because Wine has no Media Foundation H.264 decoder. The main menu still loads.

### Workshop

Subscribe in Mac Steam or on the Workshop website first. Ordinary mods go in `Mods/<meta.ini name>/` with `init.script` and `meta.ini` at the top of that folder. Questline Enabler looks up that `meta.ini` name, so a Workshop title such as `Questline Enabler [Automatic Installation!]` will not load.

Discover and Dev Picks ask Steam for the live Workshop catalog. Goldberg only answers for Workshop items registered in `steam_settings/mods`, so those tabs show "Couldn't reach Steam." Installed local mods still load from `Mods/`.

ZS+ needs a manual install. Subscribing alone does nothing. The installer patches `VM/data.win` and leaves the main `ZERO Sievert.exe` build untouched. After a game or ZS+ update, run `./games/zero-sievert/install.sh` again.

## Repair

`app_update validate` restores the original Steam DLLs and `VM/data.win`. Run `./games/zero-sievert/install.sh` again after a validate.
