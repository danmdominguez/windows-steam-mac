# ZERO Sievert on Mac

Install existing Windows game files and select Workshop mods by ID. Local setup requires no Steam account, SteamCMD, subscription list or Steam app manifest. Commands below run from the repository root on an Apple Silicon Mac.

Use `install.sh` for all installation commands. It loads the shared shell helpers and runs `lib/zero_sievert.py`. Regression tests live in `tests/test_zero_sievert.py`.

## Sikarugir setup

Put your Windows game files, including the VM folder, in `~/Games/ZERO Sievert` or set `INSTALL_DIR`. In Sikarugir Creator install template `1.0.31` and engine `WS12WineSikarugir11.0_2`. The installer uses these local versions. Quit games and other Wine sessions before setup. Sikarugir can wait on another running Wine server during prefix creation.

For an existing playable installation, use Python 3 and Apple Command Line Tools to create or refresh just the launcher. This skips DLL setup, Workshop selection and patching.

```bash
./games/zero-sievert/install.sh --sikarugir --wrapper-only
```

For a full install, use Python 3, Apple Command Line Tools, Rosetta 2 on Apple Silicon, and `7z` or `7zz` to extract Goldberg on first use. You can skip `setup-mac.sh`. Sikarugir supplies the Wine engine for both setup and gameplay. No separate Wine Stable or MetalVulkan installation is required.

```bash
./games/zero-sievert/install.sh --sikarugir
```

When a Windows tool is needed, the installer makes a temporary copy of the wrapper, removes the game link and copied game profile, and runs the Goldberg interface generator or the Workshop-supplied ZS+ patcher there. The installer checks the tool exit code and output before using the result. The temporary copy is removed at the end of the install.

In Finder, open **Applications → ZERO Sievert (Sikarugir)**. Each successful Sikarugir setup creates a missing shortcut at `/Applications/ZERO Sievert (Sikarugir).app`. The actual app and its profile stay in `~/Applications/Sikarugir/` by default. Removing the shortcut leaves the app and saves in place. To restore it, quit the game and run `./games/zero-sievert/install.sh --sikarugir --wrapper-only`.

If that name is taken or macOS denies access, the installer leaves existing items alone and prints the actual app path to open. Set `SIKARUGIR_APP` to an absolute path ending in `.app` to use another location. Use the same setting on subsequent runs. Keep the app on local storage. A sync provider can reapply Finder metadata during signing, which caused a signing failure when testing in a synced Documents folder.

- The wrapper uses its own Wine engine and DXMT. The normal local mod selection and optional Steam download flags still apply.
- The first install copies the ZERO Sievert profile from `WINEPREFIX` (default `~/.wine`) if present. Later installs reuse the wrapper and leave its saves in place. It must link to the same game directory.
- Use `./games/zero-sievert/install.sh --sikarugir --mods-only --mod 3494318014` to install a cached mod into an existing setup. Include `--sikarugir` for profile assets and launcher selection when adding or removing ZS+.
- The game files, VM patch and Mods directory are shared. Saves, enabled mods, load order and logs evolve independently. Back up `Contents/SharedSupport/prefix/drive_c/users/Sikarugir/AppData/Local/ZERO_Sievert/` inside the wrapper before replacing or deleting it.

### Follow the Mac audio output

Sikarugir installs default to `follow` audio mode. To upgrade an existing app, quit ZERO Sievert and run `./games/zero-sievert/install.sh --sikarugir --wrapper-only`. Reopen the app from Finder. Changing the Mac’s default playback device should now move game audio with it. No virtual audio device, extra service or change to system audio settings is required.

The installer uses Apple Clang to build `lib/follow_output.c` for the x86-64 Wine runtime and signs the app with `Contents/Frameworks/ZSFollowOutput.dylib` inside. A wrapper-local `DYLD_INSERT_LIBRARIES` setting loads it when Wine starts. For Wine Core Audio playback, the library uses Apple's DefaultOutput audio unit. Capture keeps Wine's HALOutput unit and its selected input device. The installed Wine driver stays intact. This was tested with engine `WS12WineSikarugir11.0_2`. Other engines may configure input and output differently.

To return to the engine’s original audio behavior, quit the game and run:

```bash
SIKARUGIR_AUDIO=stock ./games/zero-sievert/install.sh --sikarugir --wrapper-only
```

Use `SIKARUGIR_AUDIO=follow` with the same command to re-enable the fix. The wrapper remembers the selected mode across installer runs. The installer preserves other Unix commands, including the video workaround. If you rebuild the app in Creator, rerun the wrapper-only command.

#### Optional audio routing test

The silent probe uses the same Core Audio property sequence as Wine 11. It does not record audio or change any device settings. With the game closed, run these commands from the repository root. Change the default output in Control Center during each eight-second run, then switch back. Adjust the app path for a custom install.

```bash
probe_dir="$(mktemp -d)"
app="$HOME/Applications/Sikarugir/ZERO Sievert (Sikarugir).app"
clang -arch x86_64 -O2 -framework AudioToolbox -framework CoreAudio \
  games/zero-sievert/tests/audio_probe.c -o "$probe_dir/winecoreaudio.so"
"$probe_dir/winecoreaudio.so"
DYLD_INSERT_LIBRARIES="$app/Contents/Frameworks/ZSFollowOutput.dylib" \
  "$probe_dir/winecoreaudio.so"
```

The executable name lets the probe exercise the same caller check as the real driver. In the second run, `playback` should follow `system` after each change, callbacks should continue, and `capture` should match the selected input at startup. This checks Core Audio routing. A Bluetooth disconnect and reconnect during gameplay is a separate test.

## Wine Stable setup

Use Homebrew and Apple Command Line Tools with Python 3. Skip the setup step if you already have the dependencies. The shared setup script installs Wine and its prerequisites. It can skip SteamCMD entirely.

```bash
SKIP_STEAMCMD=1 ./scripts/setup-mac.sh
```

Place the Windows game files, including the VM directory, in `~/Games/ZERO Sievert`. To change that location, export `INSTALL_DIR="/path/to/ZERO Sievert"` for both installation and launch. With MetalVulkan already installed, run the following.

```bash
./games/zero-sievert/install.sh
./games/zero-sievert/launch.sh
```

For a first graphics setup, run `INSTALL_METALVULKAN=1 ./games/zero-sievert/install.sh`. This modifies the shared Wine app and prefix. Other games can be affected. The installer may fetch missing Goldberg or graphics dependencies. It never updates the game depot or looks up subscriptions during local installation.

## In-game Workshop

For a configured Sikarugir wrapper running ZS+, quit ZERO Sievert and run this once from the repository root.

```bash
./games/zero-sievert/install.sh --sikarugir --discover
```

This uses the UndertaleModCli archive in the locally cached ZS+ Workshop item `3825131148/Windows/`. Keep that item in the [default cache](#choose-mods-by-workshop-id). The installer patches the existing `VM/data.win`, including installations where ZS+ predates the installer. All launchers sharing that VM see the change. The regular game executable stays unchanged.

1. Open **ZERO Sievert (Sikarugir)** in Applications. Use **Mods → Discover** to browse, search, sort and filter by category. **Dev Picks** looks up the IDs selected by the game developers. Browsing uses public Steam pages and requires no sign-in.
2. Choose a mod you trust and click **Install**. The game checks its Workshop cache first. If the files are missing, it requests that Workshop ID through SteamCMD without subscribing.
3. On the first download, Terminal opens for a separate Workshop sign-in. Enter your Steam account name, then enter your password and approve Steam Guard directly with SteamCMD if prompted. Return to the Mods screen and wait for the download. If the session expires, click **Retry** to sign in again.
4. Click **Load mods**, then check **Installed** and turn the mod on if needed. You can stay in the game. Install one mod at a time. Quit before updating existing mods or replacing ZS+.

The Sikarugir wrapper starts the helper when you open **Mods**. Stay on that screen while signing in or downloading. Leaving **Mods** for about three seconds or quitting the game cancels a pending sign-in or download and stops the helper. If the final local file installation has already started, it finishes before the helper exits. A completed Terminal window may stay visible depending on your Terminal settings.

To try again, reopen **Mods**, find the item and select **Retry** or **Install**. Canceled downloads discard partial files and keep an existing Workshop login. Launch through the patched Sikarugir wrapper even if another launcher shares the same VM.

For downloads, install macOS SteamCMD in `~/SteamCMD` or set `STEAMCMD` to the full path of `steamcmd.sh` when applying the patch. The account must have access to the item. Browsing and installing cached items require neither SteamCMD nor a login.

The helper keeps its own SteamCMD files and account name under `~/Library/Application Support/windows-steam-mac/Workshop/1782120/`. It ignores `STEAM_USER` and starts with a separate home directory from the game downloader. SteamCMD manages its own saved session. Keep this folder private. To switch accounts, quit the game, let the helper close, and move that folder aside in Finder. The next uncached download prompts for a new sign-in.

Discover reads the public [Workshop](https://steamcommunity.com/app/1782120/workshop/) page data, including short descriptions and ratings. It uses the game’s HTTP events and preview cache. Steam can change its web format. Dev Picks uses the public file details endpoint. This feature does not enable Steam Cloud, account subscriptions or the Steam overlay.

### Expert Armorsmith repair dialogue

The Sikarugir Discover patch also handles the **Repair Armor** crash with [Expert Armorsmith & Cultists](https://steamcommunity.com/sharedfiles/filedetails/?id=3473652384) v0.2.1. A mod can register a speaker beyond the end of the game’s repair dialogue list. When that happens the game now displays its localized **Repair armor** label. Speakers with an entry keep their original text. The patch leaves repair pricing, quests, mod files and saves alone.

For an existing ZS+ installation, quit the game and rerun `./games/zero-sievert/install.sh --sikarugir --discover`. Restart through Applications. Installing the mod alone with `--mods-only` does not update the game’s dialogue code. Removing Discover also removes this fallback.

### Update or remove Discover

Rerun `--sikarugir --discover` to update the patch. The installer records the VM hash and retains the original in `.zero-sievert/before-discover-<hash>.win`. Before updating the game or changing ZS+, quit the game and restore the previous VM with the following command.

```bash
./games/zero-sievert/install.sh --sikarugir --remove-discover
```

Reapply Discover after updating ZS+. If the active VM or backup has changed, the installer stops to avoid overwriting it. Keep the matching backup and `.zero-sievert/state.json` together. Removing Discover removes the wrapper helper and leaves installed mods and the separate Workshop session in place.

## Choose mods by Workshop ID

Browse the [ZERO Sievert Workshop](https://steamcommunity.com/app/1782120/workshop/) in a browser. Copy the number after `?id=` on an item's page. For Sikarugir, quit the game and run, for example, `./games/zero-sievert/install.sh --sikarugir --mods-only --mod 3494318014` for a cached item. For missing items, see [download by ID](#download-by-id-without-subscribing).

Use **Mods → Installed** to enable local mods. Both launchers use Goldberg, which can show “Cloud on” without a live Steam connection. That label does not confirm online save backups. Without the [Discover patch](#in-game-workshop), Goldberg does not fetch the live catalog.

The default cache is `$INSTALL_DIR/steamapps/workshop/content/1782120/`. Each item is a folder named after its ID. For example, the Questline Enabler folder contains `3494318014/meta.ini` and `3494318014/init.script`. Use `--source` to specify another parent directory with the same layout.

```bash
./games/zero-sievert/install.sh --list-mods
./games/zero-sievert/install.sh --list-cached
./games/zero-sievert/install.sh --mods-only --mod 3494318014 --mod 3469706039
./games/zero-sievert/install.sh --mods-only --source "/path/to/items" --mod 3472170388
```

Use `--mods-only` to skip graphics and DLL setup. Ordinary mods can be installed this way without Wine. Applying [ZS+](https://steamcommunity.com/sharedfiles/filedetails/?id=3825131148) uses the selected Wine engine to execute the Workshop-supplied tool and script. The installer only touches mod support files in the Wine profile for Questline Enabler and ZS+. It does not manage save slots.

### Portable lists

```bash
./games/zero-sievert/install.sh --export-mods my-mods.json
./games/zero-sievert/install.sh --mods-only --mods my-mods.json
```

Export writes a new file with ID references only. It identifies legacy folders by unique content matches against cached items and recognizes the ZS+ marker. Unmatched local folders are reported and omitted. Copy the corresponding item folders separately when moving to another computer.

```json
{
  "app_id": "1782120",
  "mods": [{"id": "3494318014"}, {"id": "3469706039"}]
}
```

A JSON array of IDs also works. With no explicit ID or list, the installer reads `mods.json` in the game directory if present. Otherwise it leaves mod selection unchanged. `--vanilla` skips mod processing entirely, including that file, and leaves existing mods installed.

Selections are additive. To archive managed mods omitted from a list, explicitly use `--mods FILE --sync`. **An empty list with --sync removes every managed mod** and restores the matching original VM data for a managed ZS+ patch. Changes to Steam subscriptions have no effect on the installation.

## Optional Steam actions

### Download by ID without subscribing

Use `--download --auth` with an explicit ID or list to fetch missing files using SteamCMD. Set `STEAM_USER` to your Steam login name for the command. Enter passwords and Steam Guard codes only at the SteamCMD prompt in Terminal.app.

```bash
STEAM_USER=your_account ./games/zero-sievert/install.sh --mods-only --mod 3494318014 --download --auth
STEAM_USER=your_account ./games/zero-sievert/install.sh --mods-only --mods my-mods.json --download --auth
```

The installer sends one `workshop_download_item` command per missing ID. It skips login if all selected IDs are cached. It never subscribes, unsubscribes, requests your subscription list or updates the game depot in this mode. Access depends on Steam granting that account access to the item. A failed batch stops before mod installation. Workshop downloads run in a temporary SteamCMD directory with a fresh home and download library. This keeps the game installer’s saved session separate. Only completed items from a successful batch move into the game cache. The temporary session is discarded after the command, so explicit authentication can require a new login each time. The separate depot and subscription commands retain their existing behavior. The installer stores no login in either JSON file.

### Other optional actions

```bash
STEAM_USER=your_account ./games/zero-sievert/install.sh --download-depot
STEAM_USER=your_account ./games/zero-sievert/install.sh --list-subscriptions
STEAM_USER=your_account ./games/zero-sievert/install.sh --import-subscriptions subscriptions.json
```

The depot command runs the separate download and validation helper and then exits. It can overwrite customized depot files. Run local setup afterward. Subscription lookup displays IDs or writes a new portable list without applying it. Review the list before selecting it with `--mods`. Neither the list nor the installation state contains the account name.

To request missing IDs anonymously, add `--download` to an explicit selection, for example `./games/zero-sievert/install.sh --mods-only --mod 3469706039 --download`. This never falls back to a personal login. Steam reported a missing depot key for all 19 items in a local anonymous test, including Stackable Grenades, Questline Enabler and ZS+. Public listings do not guarantee file access. Use the existing cache or `--source` with available local files in that case.

## Recovery

- Managed folder names and hashes live in `.zero-sievert/state.json`. Conflicting names and local edits stop replacement. The installer preserves existing folder names because saves use them to identify enabled mods and their data. Previous versions of replaced folders go under `.zero-sievert/previous-*/`. Final file moves roll back on caught errors. DLL setup and profile assets are separate steps.
- Keep `.zero-sievert/vanilla-*.win` and the state file together. A legacy ZS+ patch with no matching state stays in place, with a warning. To reapply it, supply the matching original `VM/data.win` and select ID `3825131148`. Hashes detect changes and do not authenticate the publisher.
- Main and VM DLL backups retain their relative paths under `_steam_api_backup/`. A previously configured matching DLL without its original stays in place when its settings are complete. Restore an original DLL from your game files before upgrading that component. Existing player settings are preserved.
- Run `python3 -B -m unittest discover -b -s games/zero-sievert/tests` for disposable tests with stand-ins for SteamCMD, Wine and the patcher.

## Launch

### Sikarugir

Double-click **ZERO Sievert (Sikarugir)** in Applications. The installer selects `VM/ZERO Sievert.exe` when the VM contains the ZS+ signature and the main executable otherwise. Its startup script recreates the Steam app ID files. The wrapper disables Wine GStreamer because video initialization stalled in a local test. Boot and menu videos may be unavailable.

### Wine Stable

```bash
./games/zero-sievert/launch.sh
```

Use this script for the Wine Stable profile. It points Wine at MetalVulkan's MoltenVK, then starts `ZERO Sievert.exe`. If ZS+ is installed, it starts `VM/ZERO Sievert.exe` instead.

Leave the terminal open while you play. Closing it stops the game.

A successful launch reaches the main menu. The boot and menu videos can fail with `C00D36BB` because Wine has no Media Foundation H.264 decoder. The menu still loads.

## Saves and logs

Wine Stable stores GameMaker saves and mod lists in

```text
~/.wine/drive_c/users/$USER/AppData/Local/ZERO_Sievert/
```

ZS+ writes `zscoop_log.txt` in that folder. Goldberg stores its own Steam files under the game folder in `steam_settings/` and `VM/steam_settings/`.

## Why the extra fixes are required

### Goldberg

The Windows build loads `steam_api64.dll` and expects a Windows Steam client. Goldberg supplies that API locally. This setup uses Goldberg in place of Windows Steam.

### Direct3D 11 with Wine Stable

Wine's built-in Direct3D and Wine Stable's MoltenVK 1.4.1 cannot run this GameMaker build through DXVK. MetalVulkan's MoltenVK 1.4.3 reports `geometryShader=1`. Launch through `./games/zero-sievert/launch.sh` so Wine loads that MoltenVK. A successful launch log contains:

```text
SteamAPI_Init had succeeded without errors
MoltenVK version 1.4.3
geometryShader                 : 1
D3D11InternalCreateDevice: Using feature level D3D_FEATURE_LEVEL_11_1
Init: Done!
```

### Workshop

New ordinary mods go in `Mods/<meta.ini name>/` with `init.script` and `meta.ini` at the top of that folder. Questline Enabler looks up that `meta.ini` name, so a Workshop title such as `Questline Enabler [Automatic Installation!]` has to be installed under `Questline Enabler`. The installer makes the mod folder visible to Questline Enabler's Catspeak functions.

Questline Enabler 0.1.0 ships an older save sidebar. For ZERO Sievert 1.5.2 the installer builds six local menu overrides from the installed game's `ZS_vanilla/ui` files. These run the mod refresh before loading, continuing or starting a game, retaining the game's overwrite and missing-mod prompts. The Workshop cache stays unchanged.

After updating the game, quit and run `./games/zero-sievert/install.sh --mods-only --mod 3494318014` to rebuild the overrides before playing. The installer checks the legacy script and sidebar, the game and VM menus, and the expected actions. If these checks fail, it leaves the installed mod in place. Other mods that override the same menus may conflict.

ZS+ needs the VM patch. The installer patches `VM/data.win` and leaves the main `ZERO Sievert.exe` build untouched. After a game or ZS+ update, run `./games/zero-sievert/install.sh --mod 3825131148` with the current item files.

## Troubleshooting

| What you see | What to do |
| --- | --- |
| Audio goes silent after AirPods switch devices | Confirm the AirPods are selected in Control Center. For an older Sikarugir wrapper, [enable follow mode](#follow-the-mac-audio-output). If playback stays silent, save and reopen the game with the desired output connected. |
| Sikarugir setup waits for Wine | Finish other Wine sessions normally before installing. Check the ZS+ log printed by the installer if patching fails. |
| SteamCMD asks for a password and the install hangs | Run the first login in Terminal.app, approve Steam Guard, then run the install script again |
| `STEAM_USER` error | `export STEAM_USER=your_steam_account` in that terminal |
| macOS blocks Wine | System Settings > Privacy & Security > Open Anyway for Wine Stable |
| `Operation not permitted` during MetalVulkan install | Allow Terminal under System Settings > Privacy & Security > App Management, then run the install script again |
| Black screen, or DXVK skips the GPU | Launch with `./games/zero-sievert/launch.sh` from a normal terminal |
| Mods folder is empty after install | Check `--list-cached` and select IDs with `--mod` |
| ZS+ is selected and the game still starts the vanilla exe | Select `--mod 3825131148` and inspect the patch log |
| Repair Armor crashes in `npc_dialogue_get_repair` with a `text_repair` index error | Apply the [Expert Armorsmith repair dialogue update](#expert-armorsmith-repair-dialogue) and restart. |
| Questline Enabler shows an outdated sidebar warning | Rebuild with `--mods-only --mod 3494318014` and restart the game |
| Discover or Dev Picks says it could not reach Steam | Check the [Discover setup](#in-game-workshop) and retry. If Steam changes its page format, [browse the Workshop and install by ID](#choose-mods-by-workshop-id). Use **Installed** for local mods. |
| Boot or menu video fails with `C00D36BB` | Expected. Continue to the main menu |
