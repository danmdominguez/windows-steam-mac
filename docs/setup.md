# Mac setup

## Wine Stable

Install Wine Stable, not Wine Devel:

```bash
brew install --cask wine-stable
```

The wine binary is usually not on `PATH`. The scripts use:

```text
/Applications/Wine Stable.app/Contents/Resources/wine/bin/wine
```

Wine runs the Windows game through Rosetta 2 on Apple Silicon.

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

This downloads gbe_fork `release-2026_09_27` (`emu-win-release-vs22.7z`) into `~/.cache/play-windows-steam-games-on-mac/`.

## MetalVulkan

Forestrike needs this. Other Direct3D 11 games on Wine Stable usually need it too.

```bash
./scripts/install-metalvulkan.sh
```

The installer puts DXVK into `~/.wine` and MetalVulkan's MoltenVK into the Wine app. Forestrike's launch script then points Wine at that MoltenVK.
