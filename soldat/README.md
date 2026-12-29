# Soldat on Mac

Soldat is not a Windows Steam game. The Windows 1.7.1 client and installer crash in Wine on Apple Silicon. This folder installs the official experimental Mac launcher, then applies the fixes that launcher needs.

The Mac download is `soldatlauncher.app` 0.1.0. It contains an x86_64 `Soldat Client.app` with the game client and `soldatserver_x64`. Rosetta runs those binaries.

Soldat does not need Wine or Steam. Run `./scripts/setup-mac.sh` first so `innoextract` is installed, or let `./soldat/install.sh` install `innoextract` with Homebrew.

## Install

```bash
./soldat/install.sh
```

The install script does all of this:

1. Download the Mac launcher from `https://update.soldat.pl/updates/soldatlauncher-0.1.0.dmg`.
2. Download the Windows 1.7.1 archive from `https://static.soldat.pl/downloads/soldat1711.zip` and extract it with `innoextract`.
3. Copy the launcher to `~/Games/Soldat/soldatlauncher.app`.
4. Copy maps, bots, `weapons.ini`, `objects/`, and `anims/` from the Windows extract into the Mac server folder. The Mac server reads those files from its own directory, and the Mac launcher does not ship them.
5. Replace the client and server binaries with wrappers. The client wrapper starts in `Resources` and splits the launcher's single `-join` argument. The server wrapper reads `Port=` from `soldat.ini` and starts the server with `-p`.
6. Patch the dedicated server so a bot with no IP address can join.
7. Set the client window to 1600x900. The stock `r_screenwidth` and `r_screenheight` of `0` can cut off the bottom of the window.
8. Install the Settings, Local Game, and Multiplayer menus.

To install somewhere else:

```bash
INSTALL_DIR="$HOME/Games/Soldat-alt" ./soldat/install.sh
```

## Launch

```bash
./soldat/launch.sh
```

Or:

```bash
open "$HOME/Games/Soldat/soldatlauncher.app"
```

If macOS blocks the launcher, right-click `soldatlauncher.app`, choose Open, then launch again.

Local Game starts the dedicated server and joins `127.0.0.1` with an empty password. Leave `Game_Password` empty.

## Local bots

Capture the Flag and the other team games use `Random_Bots_1` for Alpha and `Random_Bots_2` for Bravo. `Random_Bots` is the deathmatch count. The default local game is Capture the Flag with 4 Alpha bots and 3 Bravo bots, so one human can still join an 8-player server.

The stock Mac server crashes when a bot joins, because the bot IP pointer is nil. `patch-server.py` skips that IP parse for bots.

The default map rotation is Arena, Aero, Blox, Bridge, and Daybreak. Those maps have no CTF flag spawns. Bots still join. Use a `ctf_` map when the flags themselves need to be on the map.

## Menus

The stock launcher Settings, Local Game, and Multiplayer pages are unfinished. The installed menus edit the files the Mac build actually reads:

- Player and graphics settings: `Soldat Client.app/Contents/Resources/configs/client.cfg`
- Game, bot, and network settings: `Soldat Client.app/Contents/MacOS/soldat.ini`
- Map rotation: both `mapslist.txt` files

The config editor can also run outside the launcher if Node is installed:

```bash
SOLDAT_HOME="$HOME/Games/Soldat" node soldat/config/serve.js
```

Then open `http://127.0.0.1:8765/`. Launching the game does not need Node.

## What this is not

This is the official Mac client and server, not the Windows `soldat.exe` build. Windows `config.exe` is not used. The Windows binaries still crash under the current Wine WoW64 path on Apple Silicon.

## Files

| Path | Purpose |
| --- | --- |
| `install.sh` | Download, extract, and apply the Mac fixes |
| `launch.sh` | Open the patched launcher |
| `patch-server.py` | Bot-join patch for `soldatserver_x64` |
| `patch-asar.py` | Launcher menu hook |
| `wrappers/` | Client and server launch wrappers |
| `config/` | Settings, Local Game, and Multiplayer pages |
| `soldat.ini` | Default local server config |
| `server.ini` | Dedicated server extras |
| `mapslist.txt` | Default map rotation |
