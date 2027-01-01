# Play Windows Steam Games on Mac

Run Windows Steam games on Apple Silicon Macs with Wine Stable or Sikarugir, Goldberg, and optional SteamCMD downloads. This repo has the install and launch steps for:

- [Intravenous](games/intravenous/) (Love2D, OpenGL)
- [Forestrike](games/forestrike/) (Unity, Direct3D 11, SteamStub)
- [ZERO Sievert](games/zero-sievert/) (GameMaker, Direct3D 11, Workshop, ZS+)
- [Soldat](soldat/) (official Mac launcher, not the Windows Steam build)

Formerly `play-windows-steam-games-on-mac`.

The scripts download the game files, install Goldberg, apply the game-specific Mac fixes, and launch the game.

Tested on Apple Silicon with Wine Stable 11.0. ZERO Sievert also supports Sikarugir 11.0 revision 2.

## What you need

- An Apple Silicon Mac
- [Homebrew](https://brew.sh)
- Apple Command Line Tools (`xcode-select --install` if `python3` is missing)
- A Steam account that owns the game for authenticated depot downloads
- Terminal.app for the first SteamCMD login

Soldat needs neither Steam nor Wine. For ZERO Sievert with existing Windows files and Sikarugir, skip the shared setup script and follow the [Sikarugir instructions](games/zero-sievert/#sikarugir-setup). Wine Stable, MetalVulkan and SteamCMD are optional for that setup.

## One-time setup

```bash
git clone https://github.com/danmdominguez/windows-steam-mac.git
cd windows-steam-mac
./scripts/setup-mac.sh
```

`setup-mac.sh` installs Rosetta if needed, installs p7zip and `innoextract`, installs Wine Stable 11.0 into `/Applications/Wine Stable.app`, and installs SteamCMD into `~/SteamCMD`. Setup details: [docs/setup.md](docs/setup.md).

For authenticated downloads, set `export STEAM_USER=your_steam_account` in Terminal.app. For a local ZERO Sievert setup with Wine Stable, use `SKIP_STEAMCMD=1 ./scripts/setup-mac.sh`.

If macOS blocks Wine the first time it starts, open System Settings > Privacy & Security and click Open Anyway for Wine Stable, then run `./scripts/setup-mac.sh` again.

## Intravenous

```bash
./games/intravenous/install.sh
./games/intravenous/launch.sh
```

That downloads app `1486630` if needed, installs Goldberg, patches `love.dll` for macOS OpenGL, and syncs subscribed Workshop mods.

Details: [games/intravenous/](games/intravenous/)

## Forestrike

```bash
./games/forestrike/install.sh
./games/forestrike/launch.sh
```

That downloads app `2325920` if needed, keeps the original Steam DLL, installs Goldberg's steamclient loader for SteamStub, installs MetalVulkan, and launches with MoltenVK 1.4.3.

If macOS blocks the MetalVulkan install with "Operation not permitted", allow Terminal under System Settings > Privacy & Security > App Management, then run the install script again.

Details: [games/forestrike/](games/forestrike/)

## ZERO Sievert

Put the Windows files in `~/Games/ZERO Sievert` or export `INSTALL_DIR`. For a double-clickable app with its own saves, follow the [Sikarugir setup](games/zero-sievert/#sikarugir-setup) and run `./games/zero-sievert/install.sh --sikarugir`. Open **ZERO Sievert (Sikarugir)** in Finder’s Applications folder. The installer creates a shortcut to the wrapper in `~/Applications/Sikarugir/` and prints the launch path.

With ZS+ and Sikarugir, [enable live Discover and Dev Picks](games/zero-sievert/#in-game-workshop) to browse inside the game without signing in. Select **Install** to add a mod while playing. Cached mods install locally. New downloads use a separate SteamCMD sign-in and never subscribe you. The patch also includes the [Expert Armorsmith repair dialogue fix](games/zero-sievert/#expert-armorsmith-repair-dialogue).

You can also browse the [ZERO Sievert Workshop](https://steamcommunity.com/app/1782120/workshop/) in a browser, [install mods by ID](games/zero-sievert/#choose-mods-by-workshop-id), then manage them in **Mods → Installed**.

The Sikarugir wrapper follows the Mac’s default playback device. To upgrade an existing app, quit the game and run `./games/zero-sievert/install.sh --sikarugir --wrapper-only`. See [audio routing and rollback](games/zero-sievert/#follow-the-mac-audio-output).

For Wine Stable with MetalVulkan, run these commands from the repository root.

```bash
./games/zero-sievert/install.sh
./games/zero-sievert/install.sh --list-cached
./games/zero-sievert/install.sh --mods-only --mod 3494318014
./games/zero-sievert/launch.sh
```

The example adds Questline Enabler from the local Workshop cache. The installer ignores `STEAM_USER` during local setup. For missing items, add `--download --auth` and set `STEAM_USER` to download by ID without subscribing. Depot downloads and subscription lookups are separate opt-in actions. Set `INSTALL_METALVULKAN=1` on the install command if you need to install the shared graphics libraries.

Details: [games/zero-sievert/](games/zero-sievert/)

## Soldat

```bash
./soldat/install.sh
./soldat/launch.sh
```

That installs the official Mac launcher, copies the missing server maps and weapons from the Windows archive, patches bot joins, and opens the launcher. Details: [soldat/](soldat/)

## Other Windows Steam games

Start with [docs/other-games.md](docs/other-games.md). The Intravenous, Forestrike, and ZERO Sievert scripts are complete for those games. A different game still needs its own engine and graphics checks.

## Layout

| Path | Purpose |
| --- | --- |
| `scripts/setup-mac.sh` | Mac prerequisites, including Wine Stable |
| `scripts/install-wine.sh` | Wine Stable 11.0 install |
| `scripts/download-game.sh` | SteamCMD Windows depot download |
| `scripts/install-goldberg.sh` | Goldberg `steam_api` replace |
| `scripts/workshop-sync.sh` | Workshop download and install |
| `scripts/install-metalvulkan.sh` | Direct3D on Metal |
| `games/intravenous/` | Intravenous notes, install, and launch |
| `games/forestrike/` | Forestrike notes, install, and launch |
| `games/zero-sievert/` | ZERO Sievert notes, install, and launch |
| `soldat/` | Soldat Mac launcher notes, install, and launch |

Game files stay in `~/Games/<GameName>` by default. Override with `GAME_ROOT` or `INSTALL_DIR`.
