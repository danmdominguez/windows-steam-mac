# ZERO Sievert on Mac

ZERO Sievert is a Windows GameMaker game, Steam app `1782120`. Mac Steam will not download that Windows depot. These steps put the Windows files on disk, replace the Steam API with Goldberg, give Wine a Direct3D 11 path that works on Apple Silicon, install Workshop mods, and apply ZS+ when that Workshop item is subscribed.

The same steps work for any Apple Silicon Mac user. Game files go in `~/Games/ZERO Sievert`. Saves go in that user's Wine prefix.

## What you need

- An Apple Silicon Mac
- [Homebrew](https://brew.sh)
- Apple Command Line Tools (`xcode-select --install` if `python3` is missing)
- A Steam account that owns ZERO Sievert
- Terminal.app for the first SteamCMD login

## One-time Mac setup

```bash
git clone https://github.com/danmdominguez/windows-steam-mac.git
cd windows-steam-mac
./scripts/setup-mac.sh
```

`setup-mac.sh` installs Rosetta if needed, p7zip, `innoextract`, Wine Stable 11.0, and SteamCMD. Details: [docs/setup.md](../../docs/setup.md).

If macOS blocks Wine the first time it starts, open System Settings > Privacy & Security and click Open Anyway for Wine Stable, then run `./scripts/setup-mac.sh` again.

## First SteamCMD login

Do this once in Terminal.app so you can type the password and approve Steam Guard:

```bash
export STEAM_USER=your_steam_account
"$HOME/SteamCMD/steamcmd.sh" +login "$STEAM_USER" +quit
```

Later installs can reuse that cached login. Keep `STEAM_USER` set in the same terminal you use for install.

## Subscribe to Workshop mods

Subscribe in Mac Steam or on the [ZERO Sievert Workshop](https://steamcommunity.com/app/1782120/workshop/) before install. Mac Steam usually will not download Workshop files for this Windows game, so the install script fetches them with SteamCMD.

Useful items:

- [ZS+](https://steamcommunity.com/sharedfiles/filedetails/?id=3825131148) (`3825131148`). Subscribing alone does nothing. The install script patches the VM build.
- Ordinary mods, including [Questline Enabler](https://steamcommunity.com/sharedfiles/filedetails/?id=3494318014) if you want that save-slot UI change.

You can install the vanilla game with no Workshop items. Re-run the install script after you subscribe to more mods.

## Install

From the repo root, in Terminal.app:

```bash
export STEAM_USER=your_steam_account
./games/zero-sievert/install.sh
```

The install script does all of this:

1. Download the Windows depot into `~/Games/ZERO Sievert` if `ZERO Sievert.exe` is missing.
2. Save the original `steam_api64.dll` files and install Goldberg for both the main exe and the `VM` exe.
3. Install MetalVulkan into Wine Stable and `~/.wine`.
4. Download subscribed Workshop items.
5. Copy ordinary Workshop mods into `Mods/<meta.ini name>/`. ZERO Sievert keys local mods by folder name, and some scripts look that name up from `meta.ini`.
6. Link `VM/Mods` to `../Mods`, because the VM build looks for mods next to `VM/ZERO Sievert.exe`.
7. If Questline Enabler is present, patch its `init.script` so the save-slot UI override can read the mod folder.
8. If ZS+ (`3825131148`) is present, back up `VM/data.win` and patch the VM build with the Windows UndertaleModTool CLI under Wine.

If the Windows files are already in another folder:

```bash
INSTALL_DIR="/path/to/ZERO Sievert" ./games/zero-sievert/install.sh
```

MetalVulkan writes into the Wine app bundle. If macOS says "Operation not permitted", allow Terminal under System Settings > Privacy & Security > App Management, then run `./games/zero-sievert/install.sh` again.

The last install line should say ZERO Sievert is ready and print the launch command.

## Launch

```bash
./games/zero-sievert/launch.sh
```

Use that script every time. It points Wine at MetalVulkan's MoltenVK, then starts `ZERO Sievert.exe`. If ZS+ is installed, it starts `VM/ZERO Sievert.exe` instead.

Leave the terminal open while you play. Closing it stops the game.

A successful launch reaches the main menu. The boot and menu videos can fail with `C00D36BB` because Wine has no Media Foundation H.264 decoder. The menu still loads.

In the Mods screen, turn on the mods you want. Installed local mods load from `Mods/`. Discover and Dev Picks show "Couldn't reach Steam." Goldberg does not provide the live Workshop catalog. Subscribed mods installed by the script still load.

## Saves and logs

GameMaker saves and mod lists live in:

```text
~/.wine/drive_c/users/$USER/AppData/Local/ZERO_Sievert/
```

ZS+ writes `zscoop_log.txt` in that folder. Goldberg stores its own Steam files under the game folder in `steam_settings/` and `VM/steam_settings/`.

## Why the extra fixes are required

### Goldberg

The Windows build loads `steam_api64.dll` and expects a Windows Steam client. Goldberg supplies that API locally. This setup uses Goldberg in place of Windows Steam.

### Direct3D 11

Wine's built-in Direct3D and Wine Stable's MoltenVK 1.4.1 cannot run this GameMaker build through DXVK. MetalVulkan's MoltenVK 1.4.3 reports `geometryShader=1`. Launch through `./games/zero-sievert/launch.sh` so Wine loads that MoltenVK. A successful launch log contains:

```text
SteamAPI_Init had succeeded without errors
MoltenVK version 1.4.3
geometryShader                 : 1
D3D11InternalCreateDevice: Using feature level D3D_FEATURE_LEVEL_11_1
Init: Done!
```

### Workshop

Ordinary mods go in `Mods/<meta.ini name>/` with `init.script` and `meta.ini` at the top of that folder. Questline Enabler looks up that `meta.ini` name, so a Workshop title such as `Questline Enabler [Automatic Installation!]` has to be installed under `Questline Enabler`. The installer also changes Questline Enabler's `init.script` so the save-slot UI override can read the mod folder. This game's Catspeak hides `let` variables from functions, and the stock script stores that folder on a `let`.

ZS+ needs the VM patch. The installer patches `VM/data.win` and leaves the main `ZERO Sievert.exe` build untouched. After a game or ZS+ update, run `./games/zero-sievert/install.sh` again.

## Troubleshooting

| What you see | What to do |
| --- | --- |
| SteamCMD asks for a password and the install hangs | Run the first login in Terminal.app, approve Steam Guard, then run the install script again |
| `STEAM_USER` error | `export STEAM_USER=your_steam_account` in that terminal |
| macOS blocks Wine | System Settings > Privacy & Security > Open Anyway for Wine Stable |
| `Operation not permitted` during MetalVulkan install | Allow Terminal under System Settings > Privacy & Security > App Management, then run the install script again |
| Black screen, or DXVK skips the GPU | Launch with `./games/zero-sievert/launch.sh` from a normal terminal |
| Mods folder is empty after install | Subscribe first, set `STEAM_USER`, then run the install script again |
| ZS+ is subscribed and the game still starts the vanilla exe | Run the install script again and confirm `VM/data.win` was patched |
| Questline Enabler says `mm_sidebar_saveslots.ui` was not found | Run the install script again so the folder name and `init.script` patch are applied |
| Discover or Dev Picks says it could not reach Steam | Expected with Goldberg. Use the Installed tab for mods already copied into `Mods/` |
| Boot or menu video fails with `C00D36BB` | Expected. Continue to the main menu |

## Repair

`app_update validate` restores the original Steam DLLs and `VM/data.win`. Run `./games/zero-sievert/install.sh` again after a validate, then launch with `./games/zero-sievert/launch.sh`.
