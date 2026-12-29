# Other Windows Steam games on Mac

Use this when the game is not Intravenous, Forestrike, or ZERO Sievert. Those games have complete install scripts. A different game needs the same download and Goldberg steps, then the extra fix that matches the failure.

Run `./scripts/setup-mac.sh` first so Wine Stable and SteamCMD are installed.

## 1. Download the Windows files

Mac Steam will not fetch a Windows depot that the Mac client treats as unavailable. Force the Windows platform:

```bash
export STEAM_USER=your_steam_account
./scripts/download-game.sh APPID "$HOME/Games/GameName"
```

Do this in Terminal.app the first time SteamCMD asks for a password.

`app_update validate` restores original game files. After Goldberg or a DLL patch is installed, validate only when you intend to repair the install, then re-apply the fixes.

## 2. Inspect the install

```bash
file "$HOME/Games/GameName"/*.exe
find "$HOME/Games/GameName" -iname 'steam_api*.dll'
```

| Finding | What to do |
| --- | --- |
| `PE32+` exe and `steam_api64.dll` | 64-bit Goldberg |
| `PE32` exe and `steam_api.dll` | 32-bit Goldberg |
| Steam DLL under `Plugins` or another subfolder | Pass that relative path to `install-goldberg.sh` |
| Game exe packed with SteamStub, or the exe exits immediately | Use Goldberg's steamclient loader and keep the original Steam DLL, as Forestrike does |
| `love.dll` | Love2D. Watch for the OpenGL / GLSL 3 failure |
| `UnityPlayer.dll` | Unity. Direct3D failures are common |

## 3. Install Goldberg

Regular Steam API replace:

```bash
./scripts/install-goldberg.sh "$HOME/Games/GameName" APPID
```

If the DLL is not beside the exe:

```bash
./scripts/install-goldberg.sh "$HOME/Games/GameName" APPID "relative/path/steam_api64.dll"
```

Always keep the original DLL. `install-goldberg.sh` writes it to `_steam_api_backup/`.

## 4. Launch with Wine

```bash
cd "$HOME/Games/GameName"
"/Applications/Wine Stable.app/Contents/Resources/wine/bin/wine" Game.exe
```

Launch from the game folder.

## 5. Match the failure to the fix

| What you see | Fix |
| --- | --- |
| `SteamAPI_Init() failed` | Goldberg is missing, the wrong bitness was used, or the DLL is not on the load path |
| Exe exits immediately, SteamStub / `.bind` | Keep the original Steam DLL and launch with Goldberg `steamclient_loader_x64.exe` plus `steamclient_extra_x64.dll` |
| `GLSL 3 shaders are not supported` | Love2D asked for an OpenGL core context without the macOS forward-compatible flag. Patch only after identifying that game's `love.dll` sequence |
| `d3d11: failed to create factory` | Install MetalVulkan, then launch with `DYLD_LIBRARY_PATH` pointing at MetalVulkan's MoltenVK, as `games/forestrike/launch.sh` does |
| DXVK log says `geometryShader` is unsupported | Wine loaded its own MoltenVK. Use the Forestrike launch environment |
| Workshop mods missing | Subscribe first, then `./scripts/workshop-sync.sh APPID INSTALL_DIR`. Download layout and load layout are often different |
| Workshop preview crash `unsupported file format` | Install `steam_settings/mod_images/<itemid>/preview.png` and set `preview_filename` |

## 6. Workshop

```bash
./scripts/workshop-sync.sh APPID "$HOME/Games/GameName"
```

The script copies items into `steam_settings/mods/<itemid>/` when `steam_settings/` exists. If `mods/` exists, it also wraps each item as `mods/<title>/files/`. That wrap is correct for Intravenous. For another game, inspect one downloaded item and the game's mod folder, then copy files into the path that game actually loads.

Restart the game after installing mods.
