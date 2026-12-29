# Mac setup

## Prerequisites

Install [Homebrew](https://brew.sh) if `brew` is missing:

```bash
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
```

If `python3` is missing, install Apple Command Line Tools:

```bash
xcode-select --install
```

## One command

```bash
./scripts/setup-mac.sh
```

That installs Rosetta 2 if needed, p7zip, `innoextract`, Wine Stable 11.0, and SteamCMD.

## Wine Stable

Use Wine Stable 11.0. `./scripts/setup-mac.sh` runs `./scripts/install-wine.sh`, which downloads this tested build:

```text
https://github.com/Gcenx/macOS_Wine_builds/releases/download/11.0_1/wine-stable-11.0_1-macos-x64.tar.xz
```

The wine binary is usually not on `PATH`. The scripts use:

```text
/Applications/Wine Stable.app/Contents/Resources/wine/bin/wine
```

If `/Applications` is not writable, Wine is installed into `~/Applications/Wine Stable.app`.

Wine runs the Windows game through Rosetta 2 on Apple Silicon.

If macOS blocks Wine the first time it starts, open System Settings > Privacy & Security and click Open Anyway for Wine Stable, then run `./scripts/setup-mac.sh` again.

## SteamCMD

```bash
./scripts/setup-mac.sh
```

That installs SteamCMD into `~/SteamCMD` if it is missing.

First login:

```bash
export STEAM_USER=your_steam_account
"$HOME/SteamCMD/steamcmd.sh" +login "$STEAM_USER" +quit
```

Type the password in Terminal.app and approve Steam Guard immediately. Later runs can use the cached login.

## Goldberg

```bash
./scripts/fetch-goldberg.sh
```

This downloads gbe_fork `release-2026_09_27` (`emu-win-release-vs22.7z`) into `~/.cache/windows-steam-mac/`. The game install scripts run this when needed.

## MetalVulkan

Forestrike and ZERO Sievert need this. Other Direct3D 11 games on Wine Stable usually need it too.

```bash
./scripts/install-metalvulkan.sh
```

The installer puts DXVK into `~/.wine` and MetalVulkan's MoltenVK into the Wine app. Forestrike's launch script then points Wine at that MoltenVK.

If macOS says "Operation not permitted", allow Terminal under System Settings > Privacy & Security > App Management, then run the installer again.
