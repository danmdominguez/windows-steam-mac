# Forestrike on Mac

Forestrike is a Windows Unity game, Steam app `2325920`. These steps download the Windows depot, start it through Goldberg's steamclient loader, and give Wine a Direct3D 11 path that works on Apple Silicon.

## Install

Run `./scripts/setup-mac.sh` first if Wine Stable or SteamCMD is missing.

```bash
export STEAM_USER=your_steam_account
./games/forestrike/install.sh
```

The install script does all of this:

1. Download the Windows depot into `~/Games/Forestrike` if `Forestrike.exe` is missing.
2. Keep the original `Forestrike_Data/Plugins/x86_64/steam_api64.dll`. A backup is stored in `_steam_api_backup/`.
3. Install Goldberg's steamclient loader into `_goldberg_loader/`, including `extra_dlls/steamclient_extra_x64.dll`.
4. Write `ColdClientLoader.ini` with the game path, app ID `2325920`, and forced injection.
5. Install MetalVulkan into Wine Stable and `~/.wine`.

If the Windows files are already in another folder:

```bash
INSTALL_DIR="/path/to/Forestrike" ./games/forestrike/install.sh
```

MetalVulkan writes into the Wine app bundle. If macOS says "Operation not permitted", allow Terminal under System Settings > Privacy & Security > App Management, then run `./games/forestrike/install.sh` again.

## Launch

```bash
./games/forestrike/launch.sh
```

Use that script every time. It starts `steamclient_loader_x64.exe`, which then starts `Forestrike.exe`.

## Why the extra fixes are required

### SteamStub

`Forestrike.exe` is packed with SteamStub. Launching the exe with the original Steam DLL, or after a normal Goldberg `steam_api64.dll` replace, exits before Unity starts.

The working launch keeps the original `steam_api64.dll` and starts the game through Goldberg `steamclient_loader_x64.exe` with:

- `ForceInjectSteamClient=1`
- `ForceInjectGameOverlayRenderer=1`
- `DllsToInjectFolder=extra_dlls`
- `extra_dlls/steamclient_extra_x64.dll`, which patches SteamStub in memory

### Direct3D 11

Wine's built-in Direct3D cannot create the feature levels Forestrike asks for. The Windows player also has no Vulkan or OpenGL Core fallback.

MetalVulkan installs DXVK and a MoltenVK build that can run Direct3D 11 on Metal. Wine Stable still loads its own older MoltenVK unless the launch script sets `DYLD_LIBRARY_PATH` to MetalVulkan's MoltenVK first. Without that, DXVK skips the GPU because `geometryShader` is missing, and Forestrike crashes while creating the Direct3D device.

A successful launch log contains:

```text
MoltenVK version 1.4.3
geometryShader                 : 1
D3D11InternalCreateDevice: Using feature level D3D_FEATURE_LEVEL_11_1
```

`Player.log` then shows:

```text
Direct3D:
    Version:  Direct3D 11.0 [level 11.1]
    Renderer: Apple ...
```

`Player.log` is at:

```text
~/.wine/drive_c/users/$USER/AppData/LocalLow/Skeleton Crew Studio/Forestrike/Player.log
```

## Repair

Do not replace Forestrike's `steam_api64.dll` with the regular Goldberg DLL. If a SteamCMD validate restored files, run `./games/forestrike/install.sh` again, then launch with `./games/forestrike/launch.sh`.
