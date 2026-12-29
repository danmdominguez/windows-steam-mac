# Play Windows Steam Games on Mac

Run Windows Steam games on Apple Silicon Macs with SteamCMD, Wine Stable, and Goldberg. This repo has the install and launch steps for:

- [Intravenous](games/intravenous/) (Love2D, OpenGL)
- [Forestrike](games/forestrike/) (Unity, Direct3D 11, SteamStub)
- [ZERO Sievert](games/zero-sievert/) (GameMaker, Direct3D 11, Workshop, ZS+)
- [Soldat](soldat/) (official Mac launcher, not the Windows Steam build)

Formerly `play-windows-steam-games-on-mac`.

The scripts download the game files, install Goldberg, apply the game-specific Mac fixes, and launch the game.

Tested on Apple Silicon with Wine Stable 11.0.

## What you need

- An Apple Silicon Mac
- [Homebrew](https://brew.sh)
- Apple Command Line Tools (`xcode-select --install` if `python3` is missing)
- A Steam account that owns Intravenous, Forestrike, or ZERO Sievert
- Terminal.app for the first SteamCMD login

Soldat does not need Steam or Wine. Intravenous, Forestrike, and ZERO Sievert do.

## One-time setup

```bash
git clone https://github.com/danmdominguez/windows-steam-mac.git
cd windows-steam-mac
./scripts/setup-mac.sh
export STEAM_USER=your_steam_account
```

`setup-mac.sh` installs Rosetta if needed, installs p7zip and `innoextract`, installs Wine Stable 11.0 into `/Applications/Wine Stable.app`, and installs SteamCMD into `~/SteamCMD`. Setup details: [docs/setup.md](docs/setup.md).

The first SteamCMD login has to happen in Terminal.app so you can type the password and approve Steam Guard.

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

Subscribe to Workshop mods first, including ZS+ if you want that patch. Then:

```bash
export STEAM_USER=your_steam_account
./games/zero-sievert/install.sh
./games/zero-sievert/launch.sh
```

That downloads app `1782120` if needed, installs Goldberg, installs MetalVulkan, copies Workshop mods into `Mods/` under each mod's `meta.ini` name, patches ZS+ into the VM build when that item is subscribed, and launches with MoltenVK 1.4.3. The first SteamCMD login has to happen in Terminal.app.

If macOS blocks the MetalVulkan install with "Operation not permitted", allow Terminal under System Settings > Privacy & Security > App Management, then run the install script again.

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
