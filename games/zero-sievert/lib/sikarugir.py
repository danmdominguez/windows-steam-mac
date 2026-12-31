from contextlib import contextmanager
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile

NAME = "ZERO Sievert (Sikarugir).app"
ENGINE = "WS12WineSikarugir11.0_2.tar.xz"
TEMPLATE = "Template-1.0.31.app"
PREFIX = Path("Contents/SharedSupport/prefix")
LINK = PREFIX / "drive_c/ZERO Sievert"
PROFILE = PREFIX / "drive_c/users/Sikarugir/AppData/Local/ZERO_Sievert"
STARTUP = r'''
game="$CONTENTSFOLD/SharedSupport/prefix/drive_c/ZERO Sievert"
for dir in "$game" "$game/VM"; do
    if [ -f "$dir/ZERO Sievert.exe" ]; then
        printf '%s\n' 1782120 > "$dir/steam_appid.txt"
    fi
done
'''


def configure(app, program):
    info = app / "Contents/Info.plist"
    data = plistlib.loads(info.read_bytes())
    if data.get("Program Name and Path") == program:
        return
    data["Program Name and Path"] = program
    info.write_bytes(plistlib.dumps(data))
    subprocess.run(["codesign", "--force", "--deep", "-s", "-", app], check=True)


def create(app, game, source):
    support = Path.home() / "Library/Application Support/Sikarugir"
    template = support / "Template" / TEMPLATE
    engine = support / "Engines" / ENGINE
    if not template.is_dir() or not engine.is_file():
        raise ValueError(f"Install {TEMPLATE} and {ENGINE} in Sikarugir Creator first.")
    shutil.copytree(template, app, symlinks=True)
    contents = app / "Contents"
    shared = contents / "SharedSupport"
    subprocess.run(["tar", "-xf", engine, "-C", shared], check=True)
    (shared / "wswine.bundle").rename(shared / "wine")
    info = contents / "Info.plist"
    data = plistlib.loads(info.read_bytes())
    data.update(CFBundleExecutable="Sikarugir", CFBundleName=app.stem,
                CFBundleIdentifier="com.dmd.zerosievert.sikarugir")
    data["CLI Custom Commands"] = 'export WINEDLLOVERRIDES="winegstreamer=;${WINEDLLOVERRIDES}"'
    icon = Path.home() / "Applications/ZERO Sievert.app/Contents/Resources/Game.icns"
    if icon.is_file():
        shutil.copy2(icon, contents / "Resources/Game.icns")
        data["CFBundleIconFile"] = "Game.icns"
    info.write_bytes(plistlib.dumps(data))
    with (contents / "Resources/Scripts/StartupScript").open("a") as out:
        out.write(STARTUP)
    print("Creating Sikarugir prefix. Quit other Wine sessions if setup waits.", flush=True)
    subprocess.run([contents / "MacOS/Sikarugir", "WSS-wineprefixcreate"],
                   env={k: v for k, v in os.environ.items() if k not in ("WINE", "WINEPREFIX")},
                   check=True)
    if not (app / PREFIX / "user.reg").is_file() or not (app / PROFILE).parent.is_dir():
        raise ValueError("Sikarugir did not initialize the Windows profile.")
    (app / LINK).symlink_to(game, target_is_directory=True)
    if source.is_dir():
        shutil.copytree(source, app / PROFILE, symlinks=True)
        print("Copied ZERO Sievert profile. Future saves are independent.")


@contextmanager
def wrapper(game, source, mods_only):
    target = Path(os.environ.get("SIKARUGIR_APP", Path.home() / "Applications/Sikarugir" / NAME)).absolute()
    if target.suffix != ".app" or target.is_symlink():
        raise ValueError(f"Expected a Sikarugir .app directory: {target}")
    new = not target.exists()
    if new and mods_only:
        raise ValueError("Run --sikarugir without --mods-only to create the wrapper first.")
    target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=target.parent) as temp:
        app = Path(temp) / target.name if new else target
        if new:
            create(app, game, source)
        wine = app / "Contents/SharedSupport/wine/bin/wine"
        if not ((app / LINK).is_symlink() and (app / LINK).resolve() == game.resolve()
                and (app / PREFIX / "user.reg").is_file() and os.access(wine, os.X_OK)
                and (app / "Contents/MacOS/Sikarugir").is_file()):
            raise ValueError(f"Not a configured ZERO Sievert wrapper for {game}: {app}")
        yield app
        if new:
            app.rename(target)
    print(f"Open {target}")
