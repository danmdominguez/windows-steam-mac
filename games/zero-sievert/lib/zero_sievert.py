import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import zipfile
from contextlib import nullcontext

import sikarugir

APP = "1782120"
PLUS = "3825131148"
QUEST = "3494318014"
GAME_DIR = Path(__file__).resolve().parents[1]
SCRIPTS = GAME_DIR.parents[1] / "scripts"


def steam(*args, **options):
    # Interactive Steam Guard prompts can arrive without a newline.
    output = bytearray()
    with subprocess.Popen(args, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, **options) as proc:
        for block in iter(lambda: proc.stdout.read1(8192), b""):
            output.extend(block)
            sys.stdout.buffer.write(block)
            sys.stdout.buffer.flush()
        if proc.wait():
            raise RuntimeError(f"SteamCMD exited with {proc.returncode}")
    return output.decode("utf-8", errors="replace").replace("\r\n", "\n")


def subscriptions(output):
    header = f"Local workshop items for App {APP}:"
    body = output.partition(header)[2]
    lines = re.split(r"Unloading Steam API\.\.\.\s*OK\b", body, maxsplit=1)
    if len(lines) != 2 or "Workshop Content folder" not in lines[0] or re.search(r"\bERROR\b", output, re.I):
        raise ValueError("Incomplete SteamCMD Workshop status. Leaving mods alone.")
    ids = set()
    body = re.sub(r"(?m)^- Item ([0-9]+) :[ \t]*\n", r"- Item \1 : ", lines[0])
    for line in body.splitlines():
        if not line.strip() or "Workshop Content folder" in line:
            continue
        if ids and re.match(r"\s*installed \(", line):
            continue
        match = re.fullmatch(r"\s*- Item ([0-9]+) : (subscribed|not subscribed|unsubscribed)\b.*", line)
        if not match:
            raise ValueError(f"Unrecognized Workshop status: {line}")
        if match[2] == "subscribed":
            ids.add(match[1])
    return ids


def plain(path):
    if path.is_symlink():
        raise ValueError(f"Unexpected symbolic link: {path}")
    return path


def digest(path):
    h = hashlib.sha256()
    with plain(path).open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def tree(path):
    if not plain(path).is_dir():
        raise ValueError(f"Expected directory: {path}")
    h = hashlib.sha256()
    for child in sorted(path.rglob("*")):
        name = child.relative_to(path).as_posix()
        if plain(child).is_dir():
            value = "dir"
        elif child.is_file():
            value = digest(child)
        else:
            raise ValueError(f"Unexpected file type: {child}")
        h.update(json.dumps([name, value]).encode())
    return h.hexdigest()


def key(name):
    if (not name or name.endswith((".", " ")) or name != name.strip()
            or re.search(r'[<>:"/\\|?*\x00-\x1f]', name)):
        raise ValueError(f"Unsafe mod folder: {name!r}")
    return unicodedata.normalize("NFD", name).casefold()


def mod_name(src):
    meta = plain(src / "meta.ini")
    if not meta.is_file():
        raise ValueError(f"Missing Workshop metadata: {meta}")
    match = re.search(r"(?im)^[ \t]*name[ \t]*=(.*)$", meta.read_text(encoding="utf-8-sig"))
    name = match[1].strip().strip('"') if match else src.name
    key(name)
    return name


def patch_quest(path):
    text = path.read_text(encoding="utf-8")
    pattern = r"(?m)^([ \t]*)(let[ \t]+)?(qle_context[ \t]*=[ \t]*QLE_GetContext\([ \t]*\)[ \t]*;?[ \t]*(?:--.*)?)$"
    patched, count = re.subn(pattern, r"\1\3", text)
    if count != 1:
        raise ValueError("Questline Enabler context assignment changed. Leaving installed mods intact.")
    if patched != text:
        path.write_text(patched, encoding="utf-8")


# Questline Enabler 0.1.0 after the context fix, with normalized newlines.
QUEST_SCRIPT = "e333171268a2b8eddf6fe2592578c74dd0b5424c05b24f115049cca408fb705c"
QUEST_SIDEBAR = "03e03795d83c93d270527fa3f7dc28e521dcee0c1d451fb5dc1b23e95fb419c8"
QUEST_ACTIONS = {
    "mm_saves.ui": ["GameLoad(slot)", "GameLoad(warnSlot)"],
    "mm_sidebar_saveslots.ui": ["GameLoad(data.saveslot)"],
    "mm_sidebar_main.ui": ["GameResume()"],
    "modal_mods_off.ui": ["if (!ModsFailedToCompile()) { GameResume() }",
                          "if (go && !ModsFailedToCompile()) { GameResume() }"],
    "mm_prepare_kit.ui": ["GameNew()"] * 3,
    "mm_new_game_items.ui": ["GameNew()"] * 2,
}


def quest_screen(name, source):
    lines = source.decode("utf-8").splitlines(keepends=True)
    actions = []
    for index, line in enumerate(lines):
        code = line.partition("//")[0]
        if "UiModRefresh" in code:
            raise ValueError(f"Game already refreshes mods in {name}. Review Questline Enabler.")
        match = re.search(r"\bGame(?:Load|Resume|New)\s*\([^()]*\)", code)
        if match:
            actions.append(code.strip())
            indent = line[:len(line) - len(line.lstrip())]
            newline = "\r\n" if line.endswith("\r\n") else "\n"
            hook = ("UiModRefresh()" + newline + indent +
                    "if (!ModsFailedToCompile()) { " + match[0] + " }")
            lines[index] = line[:match.start()] + hook + line[match.end():]
    if actions != QUEST_ACTIONS[name]:
        raise ValueError(f"Unexpected game actions in {name}. Review Questline Enabler.")
    return "".join(lines).encode("utf-8")


def adapt_quest_menus(folder, game):
    script = folder / "init.script"
    text = script.read_text(encoding="utf-8")
    old = folder / "mm_sidebar_saveslots.ui"
    if not old.exists() and old.name not in text:
        return
    if (hashlib.sha256(text.encode()).hexdigest() != QUEST_SCRIPT or
            not old.is_file() or
            hashlib.sha256(old.read_text(encoding="utf-8").encode()).hexdigest() != QUEST_SIDEBAR):
        raise ValueError("Unrecognized Questline Enabler sidebar or script. Review Workshop item 3494318014.")

    roots = [root / "ZS_vanilla/ui" for root in (game, game / "VM")
             if (root / "ZS_vanilla/ui").is_dir()]
    if not roots:
        raise ValueError("Questline Enabler requires the installed game's ZS_vanilla/ui folder.")
    # Keep the mod's path resolution and UI cache invalidation, replacing its legacy entry point.
    prefix = text.split("QLE_FindSidebarUiPath = func(){", 1)[0]
    calls = []
    for name in QUEST_ACTIONS:
        source = (roots[0] / name).read_bytes()
        if any((root / name).read_bytes() != source for root in roots[1:]):
            raise ValueError(f"Game and VM copies of {name} differ. Update both before installing.")
        with (folder / ("qle_" + name)).open("xb") as output:
            output.write(quest_screen(name, source))
        calls.append(f'QLE_ApplyMenu("{name}")')
    script.write_text(prefix + '''
QLE_ApplyMenu = func(_name){
    let root = QLE_FindModRoot()
    let success = QLE_SetUIOverride("ZS_vanilla/ui/" + _name, root + "/qle_" + _name)
    if (success == false) {
        ShowMessage("Questline Enabler could not load " + _name)
    }
}
''' + "\n".join(calls) + "\n", encoding="utf-8")
    old.unlink()


def tag_workshop_item(meta, item):
    text = meta.read_text(encoding="utf-8-sig")
    section = re.search(r"(?im)^\[leave blank\][ \t]*$", text)
    if section:
        before, rest = text[:section.end()], text[section.end():]
        block, sep, after = rest.partition("\n[")
        block = re.sub(r"(?im)^workshop_id[ \t]*=.*$", "", block)
        text = before + "\nworkshop_id=" + item + block + sep + after
    else:
        text += "\n[leave blank]\nworkshop_id=" + item + "\n"
    meta.write_text(text, encoding="utf-8")


def plan_mods(mods, sources, previous, sync, stage, tag_new=False):
    existing = {}
    for path in mods.iterdir():
        name = unicodedata.normalize("NFD", path.name).casefold()
        if name in existing:
            raise ValueError(f"Ambiguous local names: {path}")
        existing[name] = path
    owned = {}
    for item, record in previous.items():
        name = key(record["folder"])
        if name in owned:
            raise ValueError("Duplicate folder in installer state")
        if name in existing and tree(existing[name]) != record["hash"]:
            raise ValueError(f"Preserving locally modified mod: {existing[name]}")
        owned[name] = item

    records = {} if sync else previous.copy()
    moves = []
    installs = []
    claimed = {key(r["folder"]) for i, r in records.items() if i not in sources}
    legacy = {}
    if sources.keys() - previous.keys():
        for name, path in existing.items():
            if name not in owned and not path.is_symlink() and path.is_dir() and (path / "meta.ini").is_file():
                legacy.setdefault(tree(path), []).append(path)
    for item, src in sorted(sources.items()):
        folder = mod_name(src)
        original = tree(src)
        staged = stage / item
        shutil.copytree(src, staged, symlinks=True)
        if tree(staged) != original:
            raise ValueError(f"Workshop source changed while copying: {item}")
        fingerprints = {original}
        if item == QUEST:
            patch_quest(staged / "init.script")
            fingerprints.add(tree(staged))
            adapt_quest_menus(staged, mods.parent)
        tagged = tag_new or previous.get(item, {}).get("tagged", False)
        if tagged:
            tag_workshop_item(staged / "meta.ini", item)
        fingerprint = tree(staged)
        # Saves store folder names in both the enabled list and per-mod data.
        if item in previous:
            folder = previous[item]["folder"]
        else:
            matches = {p for h in fingerprints | {fingerprint} for p in legacy.get(h, [])}
            if len(matches) > 1:
                raise ValueError(f"Ambiguous local copies of Workshop item {item}")
            if matches:
                folder = next(iter(matches)).name
        name = key(folder)
        if name in claimed or owned.get(name, item) != item:
            raise ValueError(f"Workshop folder collision: {folder}")
        claimed.add(name)
        records[item] = {"folder": folder, "hash": fingerprint}
        if tagged:
            records[item]["tagged"] = True
        target = existing.get(name)
        if target and item not in previous and target not in matches:
            raise ValueError(f"Preserving unmanaged folder: {target}")
        if target and tree(target) == fingerprint:
            continue
        if target:
            moves.append(target)
        installs.append((staged, mods / folder))
    for name, item in owned.items():
        if name in existing and (item not in records or key(records[item]["folder"]) != name):
            moves.append(existing[name])
    if len(set(moves)) != len(moves):
        raise ValueError("Ambiguous legacy mod migration")
    return records, moves, installs


def check_layout(game):
    for relative in ("VM", "Mods", ".zero-sievert", "steamapps", "steamapps/workshop",
                     "steamapps/workshop/content", f"steamapps/workshop/content/{APP}",
                     "_steam_api_backup", "_steam_api_backup/VM"):
        plain(game / relative)
    link = game / "VM/Mods"
    if link.is_symlink():
        if os.readlink(link) != "../Mods":
            raise ValueError(f"Unexpected VM mod link: {link}")
    elif link.exists() and (not link.is_dir() or any(link.iterdir())):
        raise ValueError(f"Move conflicting VM mods aside first: {link}")


def patched(path, marker=b"zsmp_game_signature"):
    with plain(path).open("rb") as stream:
        header = stream.read(12)
        size = path.stat().st_size
        if (size < 1024 * 1024 or header[:4] != b"FORM" or header[8:] != b"GEN8"
                or int.from_bytes(header[4:8], "little") + 8 != size):
            raise ValueError(f"Invalid GameMaker file: {path}")
        tail = b""
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            if marker in tail + block:
                return True
            tail = block[-len(marker):]
    return False


def patch_vm(game, source, prior, stage, sync):
    if not source and (not sync or not prior):
        return prior, None
    active = plain(game / "VM/data.win")
    is_patched = patched(active)
    if not source and not is_patched:
        return None, None
    current = digest(active)
    if is_patched and (not prior or prior["output"] != current):
        raise ValueError("Untracked VM patch. Restore matching original VM/data.win before repatching.")
    manifest = game / f"steamapps/appmanifest_{APP}.acf"
    match = re.search(r'"buildid"\s+"(\d+)"', manifest.read_text(), re.I) if manifest.exists() else None
    build = match[1] if match else None
    if is_patched and build and prior.get("build") and prior["build"] != build:
        raise ValueError("VM build changed. Restore matching original VM/data.win before repatching.")
    if is_patched and not build:
        build = prior.get("build")
    base = prior["base"] if is_patched else current
    if not re.fullmatch("[0-9a-f]{64}", base):
        raise ValueError("Invalid VM backup identifier")
    backup = plain(stage.parent / f"vanilla-{base}.win")
    if not is_patched and (not backup.exists() or digest(backup) != base):
        shutil.copy2(active, stage / "base.win")
        if backup.exists():
            quarantine = Path(tempfile.mkdtemp(prefix="damaged-", dir=stage.parent))
            backup.rename(quarantine / backup.name)
        (stage / "base.win").replace(backup)
    if not backup.is_file() or digest(backup) != base or patched(backup):
        raise ValueError("VM backup missing or changed. Restore original VM/data.win before patching.")
    output = stage / "data.win"
    if not source:
        shutil.copy2(backup, output)
        print("Restoring vanilla VM data after explicit ZS+ removal.")
        return None, output

    script = source / "patch/zsmp_patch_vm.csx"
    archive = source / "Windows/UTMT_CLI_v0.9.2.0-Windows.zip"
    inputs = {"build": build, "base": base, "patch": tree(source / "patch"),
              "tool": digest(archive)}
    if is_patched and prior == dict(inputs, output=current):
        print("ZS+ inputs and installed data unchanged.")
        return prior, None

    if not os.environ.get("WINE"):
        raise ValueError("Wine is required to apply ZS+.")
    tool = stage / "tool"
    with zipfile.ZipFile(archive) as zf:
        zf.extractall(tool)
    cli, = tool.rglob("UndertaleModCli.exe")
    if not script.is_file():
        raise ValueError(f"Missing patch script: {script}")
    with tempfile.NamedTemporaryFile(dir=stage.parent, prefix="zsplus-", suffix=".log",
                                     delete=False) as log:
        print(f"Patching build {build or base[:12]}. Log: {log.name}", flush=True)
        result = subprocess.run([os.environ["WINE"], str(cli), "load", str(backup),
                                 "-s", str(script), "-o", str(output), "-f"],
                                stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT)
    if result.returncode or not output.is_file() or not patched(output):
        raise ValueError(f"ZS+ patch rejected (exit {result.returncode}). See {log.name}")
    if digest(active) != current or digest(backup) != base:
        raise ValueError("VM data changed while patching")
    return dict(inputs, output=digest(output)), output


def discover(game, state_file, state, remove):
    active = plain(game / "VM/data.win")
    prior = state.get("discover")
    if remove and not prior:
        raise ValueError("No managed Discover patch to remove.")
    if not patched(active):
        raise ValueError("Install ZS+ before enabling Discover.")
    current = digest(active)
    marker = b"gml_GlobalScript_zs_discover"
    if prior and current != prior["output"]:
        raise ValueError("VM changed since Discover installation. Leaving it untouched.")
    if not prior and patched(active, marker):
        raise ValueError("Untracked Discover patch. Restore your pre-Discover VM first.")
    original = prior["original"] if prior else current
    if not re.fullmatch("[0-9a-f]{64}", original):
        raise ValueError("Invalid Discover backup identifier")
    root = state_file.parent
    root.mkdir(exist_ok=True)
    backup = plain(root / f"before-discover-{original}.win")
    script = Path(__file__).with_name("discover") / "discover.csx"
    version = tree(script.parent)
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        stage = Path(tmp)
        if not prior and not backup.exists():
            shutil.copyfile(active, stage / "original.win")
            (stage / "original.win").rename(backup)
        if not backup.is_file() or digest(backup) != original:
            raise ValueError("Discover VM backup missing or changed.")
        output = stage / "data.win"
        updated = dict(state)
        if remove:
            shutil.copyfile(backup, output)
            del updated["discover"]
        else:
            if prior and prior["version"] == version:
                print("Discover already installed.")
                return
            archive = content_dir(game) / PLUS / "Windows/UTMT_CLI_v0.9.2.0-Windows.zip"
            with zipfile.ZipFile(archive) as zf:
                zf.extractall(stage / "tool")
            cli, = (stage / "tool").rglob("UndertaleModCli.exe")
            with tempfile.NamedTemporaryFile(dir=root, prefix="discover-", suffix=".log",
                                             delete=False) as log:
                print(f"Installing Discover. Log: {log.name}", flush=True)
                result = subprocess.run([os.environ["WINE"], cli, "load", backup, "-s",
                                         script, "-o", output, "-f"], stdin=subprocess.DEVNULL,
                                        stdout=log, stderr=subprocess.STDOUT)
            if (result.returncode or not output.is_file() or not patched(output, marker)
                    or not patched(output)):
                raise ValueError(f"Discover patch rejected. See {log.name}")
            updated["discover"] = dict(original=original, version=version, output=digest(output))
        if digest(active) != current or digest(backup) != original:
            raise ValueError("VM data changed during Discover setup.")
        commit(state_file, updated, [active], [(output, active)], stage)
        print("Discover removed." if remove else "Discover installed.")


def commit(state_file, state, moves, installs, stage):
    pending = stage / "state.json"
    pending.write_text(json.dumps(state, indent=2, ensure_ascii=False) + "\n")
    archive = Path(tempfile.mkdtemp(prefix="previous-", dir=state_file.parent)) if moves else None
    undo = []
    try:
        for path in moves:
            saved = archive / path.parent.name / path.name
            saved.parent.mkdir(exist_ok=True)
            if path.is_file():
                os.link(path, saved)
            else:
                path.rename(saved)
            undo.append((saved, path))
        for src, dest in installs:
            if dest in moves and dest.is_file() and not dest.is_symlink():
                src.replace(dest)
                continue
            if dest.exists() or dest.is_symlink():
                raise ValueError(f"Unexpected destination: {dest}")
            src.rename(dest)
            undo.append((dest, src))
        pending.replace(state_file)
    except BaseException:
        for src, dest in reversed(undo):
            if src.is_file():
                src.replace(dest)
            else:
                src.rename(dest)
        raise
    if archive:
        print(f"Previous files retained in {archive}")


def profile_dir():
    save = Path(os.environ["WINEPREFIX"]) / "drive_c/users" / (os.environ.get("USER") or Path.home().name)
    return save / "AppData/Local/ZERO_Sievert"


def save_files(source, save=None):
    save = save or profile_dir()
    save.mkdir(parents=True, exist_ok=True)
    installed = plain(save / "installed_mods.json")
    if not installed.exists():
        with installed.open("x") as out:
            out.write("[]\n")
    if not source:
        return
    patch = source / "patch"
    files = [patch / "fonts" / f"zscoop_{lang}.ttf" for lang in ("clean", "cjk", "ja", "ko")]
    files.extend(patch / "sounds" / f"zscoop_{sound}.ogg" for sound in ("horn", "scream"))
    files.extend((patch / "sounds").glob("zsjb_*.ogg"))
    copied = 0
    for src in files:
        if src.is_file():
            folder = plain(save / "zsjb") if src.name.startswith("zsjb_") else save
            folder.mkdir(exist_ok=True)
            shutil.copy2(plain(src), plain(folder / src.name))
            copied += 1
    print(f"Copied {copied} ZS+ assets into {save}")


def content_dir(game):
    return game / "steamapps/workshop/content" / APP


def cached_items(folder):
    if not plain(folder).is_dir():
        return {}
    return {p.name: p for p in folder.iterdir()
            if re.fullmatch("[1-9][0-9]{0,19}", p.name) and p.is_dir() and not p.is_symlink()}


def managed(state):
    return set(state.get("mods", {})) | ({PLUS} if state.get("patch") else set())


def synchronize(game, state_file, state, ids, *, sync=False, folder=None, save=None, new_only=False):
    check_layout(game)
    cache = cached_items(folder or content_dir(game))
    if ids is None:
        ids = managed(state).intersection(cache)
        if state.get("discover"):
            ids.discard(PLUS)
    missing = ids - cache.keys()
    if missing:
        raise ValueError(f"Missing local Workshop IDs {sorted(missing)}. Supply --source DIR containing ID folders.")
    sources = {item: cache[item] for item in ids}
    plus = sources.pop(PLUS, None)
    mods = game / "Mods"
    mods.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=state_file.parent) as tmp:
        stage = Path(tmp)
        records, moves, installs = plan_mods(mods, sources, state.get("mods", {}), sync, stage, tag_new=new_only)
        if new_only and moves:
            raise ValueError("Close the game before replacing installed files.")
        if plus and not (game / "VM/ZERO Sievert.exe").is_file():
            raise ValueError("Missing VM/ZERO Sievert.exe")
        active = game / "VM/data.win"
        if plus and not state.get("patch") and active.exists() and patched(active):
            print("Keeping existing untracked ZS+ patch. Version unknown. "
                  "Restore matching original VM/data.win to apply a new patch.", file=sys.stderr)
            plus = None
        if state.get("discover") and state.get("patch") and (plus or sync):
            raise ValueError("Remove Discover with --sikarugir --remove-discover before updating or removing ZS+.")
        patch, output = patch_vm(game, plus, state.get("patch"), stage, sync)
        if output:
            active = game / "VM/data.win"
            moves.append(active)
            installs.append((output, active))
        link = game / "VM/Mods"
        if not link.is_symlink():
            if link.exists():
                link.rmdir()
            link.symlink_to("../Mods")
        if plus or QUEST in sources:
            save_files(plus, save)
        updated = dict(state, mods=records, patch=patch)
        commit(state_file, updated, moves, installs, stage)
        print(f"Managed mods: {len(records)}. Workshop folders processed: {len(sources)}.")


def item_id(value):
    if isinstance(value, (str, int)) and re.fullmatch(r"[1-9][0-9]{0,19}", str(value)):
        if int(value) < 2 ** 64:
            return str(value)
    raise ValueError(f"Invalid Workshop ID: {value!r}")


def read_selection(path):
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and str(data.get("app_id", APP)) == APP:
        data = data.get("mods")
    if not isinstance(data, list):
        raise ValueError(f"Expected a list of Workshop IDs for app {APP} in {path}")
    return {item_id(entry.get("id") if isinstance(entry, dict) else entry) for entry in data}


def export_selection(path, ids):
    data = {"app_id": APP, "mods": [{"id": item} for item in sorted(ids)]}
    with path.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2)
        stream.write("\n")
    print(f"Wrote {len(ids)} Workshop IDs to {path}")


def steamcmd_path():
    binary = subprocess.check_output(
        ["/bin/bash", "-c", 'source "$1"; find_steamcmd', "workshop", SCRIPTS / "lib.sh"],
        text=True).strip()
    return Path(binary).resolve()


def workshop(game, user, *commands):
    return steam(steamcmd_path(), "+@sSteamCmdForcePlatformType", "windows",
                 "+force_install_dir", str(game), "+login", user, *commands, "+quit")


def copy_steamcmd(binary, client):
    # Copy the macOS runtime only. No game SteamCMD settings, login files or manifests.
    shutil.copy2(binary, client / binary.name)
    if binary.name == "steamcmd.sh":
        for name in ("steamcmd", "Frameworks", "package", "public", "*.dylib"):
            for src in binary.parent.glob(name):
                if src.is_dir():
                    shutil.copytree(src, client / src.name, symlinks=True)
                else:
                    shutil.copy2(src, client / src.name)


def download_items(game, ids, *, account=None):
    if account is not None and (not re.fullmatch(r"[a-zA-Z0-9_-]+", account)
                                or account.startswith("-") or account.lower() == "anonymous"):
        raise ValueError("--download --auth requires a Steam account name in STEAM_USER.")

    commands = []
    for item in sorted(ids):
        commands.extend(["+workshop_download_item", APP, item, "validate"])
    binary = steamcmd_path()
    cache = content_dir(game)
    cache.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=cache, prefix=".download-") as tmp:
        root = Path(tmp)
        client, home, library = root / "client", root / "home", root / "library"
        for directory in (client, home, library):
            directory.mkdir()
        copy_steamcmd(binary, client)
        env = {k: os.environ[k] for k in ("PATH", "USER", "LANG", "TERM", "TMPDIR") if k in os.environ}
        env.update(HOME=str(home), INSTALL_DIR=str(library))
        result = steam(client / binary.name, "+@sSteamCmdForcePlatformType", "windows",
                       "+force_install_dir", str(library), "+login", account or "anonymous",
                       *commands, "+quit", cwd=client, env=env,
                       stdin=None if account else subprocess.DEVNULL)
        done = set(re.findall(r"Success\. Downloaded item ([0-9]+)\b", result))
        files = cached_items(content_dir(library))
        missing = ids - (done & files.keys())
        if missing or "ERROR!" in result:
            mode = "Authenticated" if account else "Anonymous"
            raise ValueError(f"{mode} download incomplete for {sorted(missing or ids)}. "
                             "Use --source DIR with local files. No game login was reused.")
        for item in sorted(ids):
            target = plain(cache / item)
            if target.exists():
                raise ValueError(f"Workshop cache changed during download: {item}")
            files[item].rename(target)


def options():
    parser = argparse.ArgumentParser(prog="install.sh", description="Configure local ZERO Sievert files.")
    parser.add_argument("game", type=Path, help=argparse.SUPPRESS)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--discover", action="store_true", help="Enable live Workshop browsing on an existing Sikarugir ZS+ VM")
    action.add_argument("--remove-discover", action="store_true", help="Restore the pre-Discover VM")
    action.add_argument("--list-mods", action="store_true", help="List installed folders and managed IDs")
    action.add_argument("--list-cached", action="store_true", help="List available local IDs")
    action.add_argument("--export-mods", type=Path, metavar="FILE", help="Write identified installed IDs to a new file")
    action.add_argument("--list-subscriptions", action="store_true", help="Query SteamCMD only")
    action.add_argument("--import-subscriptions", type=Path, metavar="FILE", help="Save SteamCMD IDs without installing")
    action.add_argument("--download-depot", action="store_true", help="Run the separate Steam depot downloader only")
    parser.add_argument("--mod", action="append", default=[], metavar="ID", help="Add a Workshop ID (repeatable)")
    parser.add_argument("--mods", type=Path, metavar="FILE", help="Read a portable JSON list")
    parser.add_argument("--source", type=Path, metavar="DIR", help="Parent directory of local ID folders")
    parser.add_argument("--wrapper-only", action="store_true", help="Wrap an existing setup without changing game files (requires --sikarugir)")
    parser.add_argument("--sikarugir", action="store_true", help="Create or reuse a Sikarugir app with its own saves")
    parser.add_argument("--mods-only", action="store_true", help="Skip Wine setup and DLL installation")
    parser.add_argument("--sync", action="store_true", help="Archive managed items absent from --mods FILE")
    parser.add_argument("--download", action="store_true", help="Fetch missing IDs with SteamCMD (anonymous by default)")
    parser.add_argument("--auth", action="store_true",
                        help="Use STEAM_USER for --download without subscribing or querying subscriptions")
    parser.add_argument("--vanilla", action="store_true", help="Skip mod processing and leave existing mods alone")
    args = parser.parse_args()
    standalone = any((args.list_mods, args.list_cached, args.export_mods, args.list_subscriptions,
                      args.import_subscriptions, args.download_depot))
    if (args.discover or args.remove_discover) and (not args.sikarugir or args.source or args.vanilla
            or args.wrapper_only or args.mod or args.mods or args.mods_only or args.sync or args.download):
        parser.error("Use --sikarugir with --discover or --remove-discover alone")
    if args.wrapper_only and (not args.sikarugir or args.source or args.vanilla):
        parser.error("--wrapper-only requires --sikarugir without other setup options")
    if (standalone or args.vanilla or args.wrapper_only) and any((args.mod, args.mods, args.mods_only, args.sync, args.download)):
        parser.error("Use a single action or supply mod installation options")
    if standalone and (args.sikarugir or args.vanilla or (args.source and not args.list_cached)):
        parser.error("Unexpected options for this action")
    if args.sync and not args.mods:
        parser.error("--sync requires --mods FILE")
    if args.auth and not args.download:
        parser.error("--auth requires --download")
    if args.download and (args.source or not (args.mod or args.mods)):
        parser.error("--download requires --mod or --mods and uses the game's Workshop cache")
    return args


def inventory(game, state):
    labels = {key(r["folder"]): i for i, r in state.get("mods", {}).items()}
    mods = plain(game / "Mods")
    folders = sorted(p for p in mods.iterdir() if p.is_dir()) if mods.is_dir() else []
    matches = {}
    if any(unicodedata.normalize("NFD", p.name).casefold() not in labels for p in folders):
        for item, src in cached_items(content_dir(game)).items():
            if item == PLUS or item in labels.values() or not (src / "meta.ini").is_file():
                continue
            try:
                matches.setdefault(tree(src), set()).add(item)
                if item == QUEST:
                    with tempfile.TemporaryDirectory() as tmp:
                        clone = Path(tmp) / item
                        shutil.copytree(src, clone, symlinks=True)
                        patch_quest(clone / "init.script")
                        matches.setdefault(tree(clone), set()).add(item)
                        adapt_quest_menus(clone, game)
                        matches.setdefault(tree(clone), set()).add(item)
            except (ValueError, OSError) as error:
                print(f"Skipping cache comparison for {item}: {error}", file=sys.stderr)
    for path in folders:
        item = labels.get(unicodedata.normalize("NFD", path.name).casefold())
        if not item and matches and not path.is_symlink():
            try:
                candidates = matches.get(tree(path), set())
                if len(candidates) == 1:
                    item, = candidates
            except (ValueError, OSError) as error:
                print(error, file=sys.stderr)
        yield item, path.name
    active = game / "VM/data.win"
    if active.is_file() and patched(active):
        yield PLUS, "ZS+ (VM patch detected)"


def configure_wrapper(app, game):
    vm = game / "VM/data.win"
    program = "VM/ZERO Sievert.exe" if vm.is_file() and patched(vm) else "ZERO Sievert.exe"
    if not (game / program).is_file():
        raise ValueError(f"Missing {game / program}")
    sikarugir.configure(app, "/ZERO Sievert/" + program)


def run(args):
    game = args.game.resolve()
    if args.download_depot:
        subprocess.run([SCRIPTS / "download-game.sh", APP, game], check=True)
        return
    if args.list_subscriptions or args.import_subscriptions:
        user = os.environ.get("STEAM_USER")
        if not user:
            raise ValueError("Subscription lookup requires STEAM_USER. Use --list-cached for local items.")
        ids = subscriptions(workshop(game, user, "+workshop_status", APP))
        if args.import_subscriptions:
            export_selection(args.import_subscriptions, ids)
        else:
            print(f"Subscriptions ({len(ids)}):", *sorted(ids))
        return

    steam_user = os.environ.pop("STEAM_USER", "")
    folder = args.source or content_dir(game)
    if args.list_cached:
        for item, src in sorted(cached_items(folder).items()):
            try:
                title = mod_name(src)
            except (OSError, ValueError) as error:
                title = f"[{error}]"
            print(f"{item}\t{title}")
        return

    state_file = plain(plain(game / ".zero-sievert") / "state.json")
    state = json.loads(state_file.read_text()) if state_file.exists() else {}
    if args.export_mods or args.list_mods:
        rows = list(inventory(game, state))
        if args.export_mods:
            for item, title in rows:
                if not item:
                    print(f"Omitting local mod without an ID: {title}", file=sys.stderr)
            export_selection(args.export_mods, {item for item, _ in rows if item})
        else:
            for item, title in rows:
                print(f"{item or 'local'}\t{title}")
        return

    check_layout(game)
    if args.discover or args.remove_discover:
        with sikarugir.wrapper(game, profile_dir(), True) as app:
            with sikarugir.workshop_support(app, args.remove_discover):
                discover(game, state_file, state, args.remove_discover)
        return
    for file in ("ZERO Sievert.exe",) if args.mods_only else ("ZERO Sievert.exe", "steam_api64.dll", "VM/steam_api64.dll"):
        if not plain(game / file).is_file():
            raise ValueError(f"Missing {game / file}. Supply Windows files via INSTALL_DIR or use --download-depot separately.")
    if not (game / "VM").is_dir():
        raise ValueError(f"Missing VM directory in {game}")
    if args.wrapper_only:
        with sikarugir.wrapper(game, profile_dir(), False) as app:
            configure_wrapper(app, game)
        return
    ids = {item_id(value) for value in args.mod}
    if args.mods:
        ids.update(read_selection(args.mods))
    elif not ids and not args.vanilla and (game / "mods.json").is_file():
        ids = read_selection(game / "mods.json")
    missing = ids - cached_items(folder).keys()
    if missing:
        if not args.download:
            raise ValueError(f"Missing local IDs {sorted(missing)} in {folder}. Use --source DIR or try --download.")
        download_items(game, missing, account=steam_user if args.auth else None)
    if not args.sikarugir and not args.mods_only and not os.environ.get("WINE"):
        raise ValueError("Wine is required for DLL setup. For a configured game use --sikarugir --wrapper-only.")
    runtime = sikarugir.wrapper(game, profile_dir(), args.mods_only) if args.sikarugir else nullcontext()
    with runtime as app:
        install(game, state_file, state, ids, folder, args, app)
        if app:
            configure_wrapper(app, game)
    print("Installation finished. Launch and mod loading were not tested.")
    if not args.sikarugir:
        print(GAME_DIR / "launch.sh")


def install(game, state_file, state, ids, folder, args, app):
    if not args.mods_only and not args.sikarugir:
        if os.environ.get("INSTALL_METALVULKAN") == "1":
            subprocess.run([SCRIPTS / "install-metalvulkan.sh"], check=True)
        elif not (Path(os.environ["MVK"]).is_file() and
                  (Path(os.environ["WINEPREFIX"]) / "drive_c/windows/system32/d3d11.dll").is_file()):
            raise ValueError("Missing MoltenVK or D3D11. INSTALL_METALVULKAN=1 enables shared Wine changes.")
    if not args.mods_only:
        for dll in ("steam_api64.dll", "VM/steam_api64.dll"):
            subprocess.run([SCRIPTS / "install-goldberg.sh", game, APP, dll], check=True)
    if not args.vanilla:
        state_file.parent.mkdir(exist_ok=True)
        save = app / sikarugir.PROFILE if app else None
        synchronize(game, state_file, state, ids, sync=args.sync, folder=folder, save=save)


if __name__ == "__main__":
    try:
        run(options())
    except (ValueError, RuntimeError, OSError, subprocess.CalledProcessError, zipfile.BadZipFile) as error:
        sys.exit(f"Installation stopped: {error}")
