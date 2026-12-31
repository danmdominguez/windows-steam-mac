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
    original = info.read_bytes()
    data = plistlib.loads(original)
    if data.get("Program Name and Path") == program:
        return
    data["Program Name and Path"] = program
    try:
        info.write_bytes(plistlib.dumps(data))
        sign(app)
    except (OSError, subprocess.CalledProcessError):
        info.write_bytes(original)
        raise


def sign(app):
    # Finder adds this attribute to some app directories after they are opened.
    for bundle in (app, app / "Contents/Configure.app"):
        if bundle.is_dir() and not bundle.is_symlink():
            attrs = subprocess.check_output(["xattr", bundle], text=True).splitlines()
            if "com.apple.FinderInfo" in attrs:
                subprocess.run(["xattr", "-d", "com.apple.FinderInfo", bundle], check=True)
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
    # Stage outside file-provider folders when an atomic rename is possible.
    staging = Path(tempfile.gettempdir()).resolve()
    if staging.stat().st_dev != target.parent.stat().st_dev:
        staging = target.parent
    with tempfile.TemporaryDirectory(dir=staging) as temp:
        app = Path(temp) / target.name if new else target
        if new:
            create(app, game, source)
        wine = app / "Contents/SharedSupport/wine/bin/wine"
        if not ((app / LINK).is_symlink() and (app / LINK).resolve() == game.resolve()
                and (app / PREFIX / "user.reg").is_file() and os.access(wine, os.X_OK)
                and (app / "Contents/MacOS/Sikarugir").is_file()):
            raise ValueError(f"Not a configured ZERO Sievert wrapper for {game}: {app}")
        with setup_runtime(app):
            yield app
        if new:
            app.rename(target)
    print(f"Open {target}")


@contextmanager
def setup_runtime(app):
    with tempfile.TemporaryDirectory(prefix="zs-tools-") as temp:
        # Both setup utilities already use WINE as their executable entry point.
        tools = {"WINE": str(Path(__file__).with_name("sikarugir_tools.py")),
                 "ZS_SOURCE_APP": str(app), "ZS_TOOLS_APP": str(Path(temp).resolve() / "Setup.app")}
        previous = {k: os.environ.get(k) for k in tools}
        os.environ.update(tools)
        try:
            yield app
        finally:
            for key, value in previous.items():
                if value is None:
                    os.environ.pop(key, None)
                else:
                    os.environ[key] = value
