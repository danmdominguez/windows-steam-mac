"""Sikarugir Workshop worker. No Steam client runs until an item needs downloading."""
import fcntl
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sikarugir
import zero_sievert as z

SESSION = Path.home() / "Library/Application Support/windows-steam-mac/Workshop" / z.APP
SIGNIN = "Steam sign-in needed. Please retry."


def write(path, text):
    with tempfile.NamedTemporaryFile("w", dir=path.parent, delete=False) as f:
        f.write(text)
    os.replace(f.name, path)


def client():
    home = SESSION / "home"
    runtime = SESSION / "client"
    home.mkdir(parents=True, exist_ok=True, mode=0o700)
    if not (runtime / "steamcmd.sh").is_file():
        sources = [Path.home() / name / "steamcmd.sh" for name in ("SteamCMD", "Steam", "steamcmd")]
        location = HERE / "steamcmd-path"
        if location.exists():
            sources.insert(0, Path(location.read_text()))
        source = next((x for x in sources if x.is_file()), None)
        if source is None:
            raise ValueError("Install SteamCMD first.")
        runtime.mkdir(exist_ok=True)
        z.copy_steamcmd(source, runtime)
    return runtime / "steamcmd.sh", dict(HOME=str(home), PATH="/usr/bin:/bin:/usr/sbin:/sbin",
        USER=os.environ.get("USER", ""), TERM=os.environ.get("TERM", "xterm-256color"))


def login():
    binary, env = client()
    print("ZERO Sievert Workshop only. Enter your password and Steam Guard directly in SteamCMD.")
    name = input("Steam account name: ").strip()
    if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_-]*", name) or name.lower() == "anonymous":
        raise ValueError("Invalid account name.")
    subprocess.run([binary, "+login", name, "+quit"], cwd=binary.parent, env=env, check=True)
    write(SESSION / "account", name)
    print("Return to ZERO Sievert. The installer will check Steam access.")


def download(game, item, notify):
    binary, env = client()
    account = SESSION / "account"
    if not account.exists():
        notify("Sign in to SteamCMD in Terminal.")
        subprocess.run(["/usr/bin/open", "-a", "Terminal", HERE / "Workshop Login.command"], check=True)
        for _ in range(360):
            if account.exists():
                break
            time.sleep(0.5)
        else:
            raise ValueError(SIGNIN)
    name = z.plain(account).read_text()
    if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_-]*", name):
        raise ValueError(SIGNIN)
    notify("Downloading from Steam...")
    cache = z.content_dir(game)
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache, prefix=".workshop-") as tmp:
        args = [binary, "+@sSteamCmdForcePlatformType", "windows", "+force_install_dir", tmp,
                "+login", name, "+workshop_download_item", z.APP, item, "validate", "+quit"]
        try:
            result = subprocess.run(args, cwd=binary.parent, env=env, stdin=subprocess.DEVNULL,
                                    stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=360)
        except subprocess.TimeoutExpired:
            account.unlink(missing_ok=True)
            raise ValueError(SIGNIN)
        text = result.stdout.decode(errors="replace")
        if result.returncode or not re.search(r"Success\. Downloaded item " + item + r"\b", text):
            if "Downloading item " + item not in text:
                account.unlink(missing_ok=True)
                raise ValueError(SIGNIN)
            raise ValueError("Steam could not download this mod.")
        source = z.cached_items(z.content_dir(Path(tmp))).get(item)
        if not source or not (source / "meta.ini").is_file():
            raise ValueError("Steam returned no mod files.")
        z.tree(source)
        dest = z.plain(cache / item)
        if not dest.exists():
            source.rename(dest)


def install(game, profile, item, notify):
    item = z.item_id(item)
    if item == z.PLUS:
        raise ValueError("Update ZS+ with the game closed.")
    z.check_layout(game)
    if item not in z.cached_items(z.content_dir(game)):
        download(game, item, notify)
    notify("Installing...")
    state_file = z.plain(game / ".zero-sievert/state.json")
    state = json.loads(state_file.read_text())
    src = z.cached_items(z.content_dir(game))[item]
    folder = state.get("mods", {}).get(item, {}).get("folder") or z.mod_name(src)
    z.key(folder)
    if z.plain(game / "Mods" / folder).exists():
        raise ValueError("Already present. Check Installed.")
    z.synchronize(game, state_file, state, {item}, save=profile, new_only=True)


def active(profile):
    try:
        return 0 <= time.time() - (profile / "zs_menu.txt").lstat().st_mtime < 3
    except FileNotFoundError:
        return False


def serve(app):
    profile = app / sikarugir.PROFILE
    game = (app / sikarugir.LINK).resolve(strict=True)
    request = profile / "zs_request.json"
    status = profile / "zs_status.json"
    while active(profile):
        time.sleep(0.2)
        if not request.is_file() or request.is_symlink() or time.time() - request.stat().st_mtime > 12:
            continue
        try:
            data = json.loads(request.read_text())
            item = z.item_id(data["item"])
            token = data["token"]
            if not isinstance(token, str) or not re.fullmatch("[0-9-]{1,60}", token):
                continue
        except (ValueError, KeyError, TypeError, FileNotFoundError):
            continue
        request.unlink()
        def report(note, phase="busy"):
            write(status, json.dumps(dict(item=item, token=token, phase=phase, note=note)))
        report("Checking files...")
        try:
            install(game, profile, item, report)
        except (ValueError, OSError, RuntimeError, subprocess.SubprocessError) as err:
            print(type(err).__name__, flush=True)
            report(str(err) if isinstance(err, ValueError) and len(str(err)) < 62 else "Install failed. Check mod files.", "error")
        else:
            report("Ready to load.", "ready")


if __name__ == "__main__":
    os.umask(0o077)
    SESSION.mkdir(parents=True, exist_ok=True, mode=0o700)
    if sys.argv[1:] == ["login"]:
        login()
    else:
        with (SESSION / "worker.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                sys.exit(0)
            serve(HERE.parents[2])
