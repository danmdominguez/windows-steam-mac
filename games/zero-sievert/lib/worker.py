"""Sikarugir Workshop worker. No Steam client runs until an item needs downloading."""
import fcntl
import json
import os
from pathlib import Path
import re
import select
import signal
import termios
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


def require_active(profile):
    if os.getppid() == 1 or not active(profile):
        raise ValueError("Install canceled. Retry when ready.")


def run_client(args, env, check, interactive=False):
    check()
    options = {} if interactive else dict(stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                           stderr=subprocess.STDOUT)
    deadline = time.monotonic() + 360
    # Keep the script and its SteamCMD child in a private process group.
    with subprocess.Popen(args, cwd=args[0].parent, env=env, start_new_session=True, **options) as proc:
        try:
            while True:
                check()
                if time.monotonic() >= deadline:
                    raise subprocess.TimeoutExpired(args, 360)
                try:
                    output, _ = proc.communicate(timeout=0.25)
                    return subprocess.CompletedProcess(args, proc.returncode, output)
                except subprocess.TimeoutExpired:
                    continue
        finally:
            if proc.returncode is None:
                try:
                    os.killpg(proc.pid, signal.SIGTERM)
                    time.sleep(0.25)
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass


def account_name(check):
    print("Steam account name: ", end="", flush=True)
    while True:
        check()
        if select.select([sys.stdin], [], [], 0.25)[0]:
            return sys.stdin.readline().strip()


def login():
    pending = SESSION / "pending"
    attempt = z.plain(SESSION / z.plain(pending).read_text())
    if attempt.parent != SESSION or not attempt.name.startswith("login-") or not attempt.is_dir():
        raise ValueError(SIGNIN)

    def check():
        if not attempt.is_dir():
            raise ValueError("Sign-in canceled.")

    result = attempt / "result"
    try:
        binary, env = client()
        print("ZERO Sievert Workshop only. Enter your password and Steam Guard directly in SteamCMD.")
        name = account_name(check)
        if not re.fullmatch(r"[a-zA-Z0-9_][a-zA-Z0-9_-]*", name) or name.lower() == "anonymous":
            raise ValueError("Invalid account name.")
        settings = termios.tcgetattr(0) if os.isatty(0) else None
        try:
            run_client([binary, "+login", name, "+quit"], env, check, interactive=True).check_returncode()
        finally:
            if settings is not None:
                termios.tcsetattr(0, termios.TCSANOW, settings)
        check()
        write(result, name)
        print("Return to ZERO Sievert. The installer will check Steam access.")
    finally:
        if attempt.exists() and not result.exists():
            write(result, "")


def sign_in(profile):
    pending = SESSION / "pending"
    with tempfile.TemporaryDirectory(dir=SESSION, prefix="login-") as tmp:
        attempt = Path(tmp)
        result = attempt / "result"
        write(pending, attempt.name)
        try:
            subprocess.run(["/usr/bin/open", "-a", "Terminal", HERE / "Workshop Login.command"],
                           check=True, timeout=5)
            deadline = time.monotonic() + 180
            while time.monotonic() < deadline:
                require_active(profile)
                if result.is_file():
                    name = z.plain(result).read_text()
                    if not name:
                        break
                    write(SESSION / "account", name)
                    return
                time.sleep(0.25)
            raise ValueError(SIGNIN)
        finally:
            pending.unlink(missing_ok=True)


def download(game, profile, item, notify):
    binary, env = client()
    require_active(profile)
    account = SESSION / "account"
    if not account.exists():
        notify("Sign in to SteamCMD in Terminal.")
        sign_in(profile)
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
            result = run_client(args, env, lambda: require_active(profile))
            require_active(profile)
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
        download(game, profile, item, notify)
    require_active(profile)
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
    while os.getppid() != 1 and active(profile):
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
        signal.signal(signal.SIGHUP, signal.default_int_handler)
        try:
            login()
        except (KeyboardInterrupt, ValueError, OSError, subprocess.SubprocessError) as err:
            sys.exit(str(err) if isinstance(err, ValueError) else "Sign-in ended.")
    else:
        with (SESSION / "worker.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                sys.exit(0)
            serve(HERE.parents[2])
