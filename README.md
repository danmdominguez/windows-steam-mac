# Play Windows Steam Games on Mac

Run Windows Steam games on Apple Silicon Macs with SteamCMD, Wine Stable, and Goldberg. This repo has the exact install and launch steps for:

- [Intravenous](games/intravenous/) (Love2D, OpenGL)
- [Forestrike](games/forestrike/) (Unity, Direct3D 11, SteamStub)
- [Soldat](soldat/) (official Mac launcher, not the Windows Steam build)

Formerly `play-windows-steam-games-on-mac`.

The scripts download the Windows files you already own, install Goldberg, apply the game-specific Mac fixes, and launch the game. You do not need an extra troubleshooting pass after the install script finishes.

Tested on Apple Silicon with Wine Stable 11.0.

## What you need

- An Apple Silicon Mac
- Wine Stable in `/Applications/Wine Stable.app`  
  `brew install --cask wine-stable`
- A Steam account that owns the game
- Terminal.app for the first SteamCMD login

## One-time setup

```bash
git clone https://github.com/danmdominguez/windows-steam-mac.git
cd windows-steam-mac
./scripts/setup-mac.sh
export STEAM_USER=your_steam_account
```

`setup-mac.sh` installs Rosetta if needed, checks Wine, installs 7-Zip if needed, and installs SteamCMD into `~/SteamCMD`.

The first SteamCMD login has to happen in Terminal.app so you can type the password and approve Steam Guard.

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

Details: [games/forestrike/](games/forestrike/)

## Soldat

```bash
./soldat/install.sh
./soldat/launch.sh
```

That installs the official Mac launcher, copies the missing server maps and weapons from the Windows archive, patches bot joins, and opens the launcher. Details: [soldat/](soldat/)

## Other Windows Steam games

Start with [docs/other-games.md](docs/other-games.md). The Intravenous and Forestrike scripts are complete for those two games. A different game still needs its own engine and graphics checks.

## Layout

| Path | Purpose |
| --- | --- |
| `scripts/setup-mac.sh` | Mac prerequisites |
| `scripts/download-game.sh` | SteamCMD Windows depot download |
| `scripts/install-goldberg.sh` | Goldberg `steam_api` replace |
| `scripts/workshop-sync.sh` | Workshop download and install |
| `scripts/install-metalvulkan.sh` | Direct3D on Metal |
| `games/intravenous/` | Intravenous notes, install, and launch |
| `games/forestrike/` | Forestrike notes, install, and launch |
| `soldat/` | Soldat Mac launcher notes, install, and launch |

Game files stay in `~/Games/<GameName>` by default. Override with `GAME_ROOT` or `INSTALL_DIR`.
