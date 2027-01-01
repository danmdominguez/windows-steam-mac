#!/usr/bin/env python3
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile

from sikarugir import LINK, PREFIX, PROFILE, sign


def prepare(source, app):
    subprocess.run(["cp", "-cR", source, app], check=True)
    (app / LINK).unlink()
    profile = app / PROFILE
    if profile.is_dir() and not profile.is_symlink():
        shutil.rmtree(profile)
    contents = app / "Contents"
    info = contents / "Info.plist"
    settings = plistlib.loads(info.read_bytes())
    settings.update(CFBundleIdentifier="local.zerosievert.setup", CFBundleName="ZERO Sievert Setup")
    settings["Program Name and Path"] = "/zs-setup.bat"
    settings["CLI Custom Commands"] = ""
    info.write_bytes(plistlib.dumps(settings))
    (contents / "Resources/Scripts/StartupScript").write_text("#!/bin/sh\n")
    # Finder metadata on a previously opened app prevents signing the copy.
    for attr in ("com.apple.FinderInfo", "com.apple.ResourceFork"):
        subprocess.run(["xattr", "-drs", attr, app], check=True)
    sign(app)


def stage(job, args):
    # Only fixed DOS names enter the batch file. User paths stay on the Mac side.
    exe = Path(args[0]).resolve()
    if exe.name == "generate_interfaces_x64.exe" and args[1:] == ["steam_api64.dll"]:
        shutil.copyfile(exe, job / "generate.exe")
        shutil.copyfile("steam_api64.dll", job / "steam_api64.dll")
        return "generate.exe steam_api64.dll", "steam_interfaces.txt", Path("steam_interfaces.txt")
    if (exe.name == "UndertaleModCli.exe" and len(args) == 8 and
            args[1::2] == ["load", "-s", "-o", "-f"] and
            Path(args[4]).name in ("zsmp_patch_vm.csx", "discover.csx")):
        (job / "tool").symlink_to(exe.parent)
        (job / "patch").symlink_to(Path(args[4]).resolve().parent)
        shutil.copyfile(args[2], job / "base.win")
        command = (r"tool\UndertaleModCli.exe load %CD%\base.win "
                   rf"-s %CD%\patch\{Path(args[4]).name} -o %CD%\result.win -f")
        return command, "result.win", Path(args[6])
    raise ValueError(f"Unsupported Sikarugir setup command: {exe.name}")


def run(app, args):
    drive = app / PREFIX / "drive_c"
    with tempfile.TemporaryDirectory(dir=drive, prefix="zsjob-") as tmp:
        job = Path(tmp)
        command, output, destination = stage(job, args)
        batch = ("@echo off\n"
                 f"cd /d C:\\{job.name} || exit /b 1\n"
                 f"{command} < NUL > tool.log 2>&1\n"
                 "echo %errorlevel% > status.txt\n")
        (drive / "zs-setup.bat").write_bytes(batch.replace("\n", "\r\n").encode("ascii"))
        env = {k: v for k, v in os.environ.items() if k not in ("WINE", "WINEDEBUG", "WINEPREFIX")}
        proc = subprocess.run([app / "Contents/MacOS/Sikarugir"], env=env, stdin=subprocess.DEVNULL)
        if (job / "tool.log").is_file():
            print((job / "tool.log").read_text(errors="replace"))
        status = job / "status.txt"
        code = status.read_text().strip() if status.is_file() else "missing"
        result = job / output
        if proc.returncode or code != "0" or not result.is_file() or not result.stat().st_size:
            raise ValueError(f"Sikarugir launcher exit {proc.returncode}, tool exit {code}, expected {output}")
        with result.open("rb") as src, destination.open("xb") as dst:
            shutil.copyfileobj(src, dst)


if __name__ == "__main__":
    try:
        bundle = Path(os.environ["ZS_TOOLS_APP"])
        if not bundle.exists():
            prepare(Path(os.environ["ZS_SOURCE_APP"]), bundle)
        run(bundle, sys.argv[1:])
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(f"Sikarugir setup failed: {error}")
