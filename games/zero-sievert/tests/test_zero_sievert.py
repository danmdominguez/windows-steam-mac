import json
import os
import plistlib
from pathlib import Path
import shutil
import shlex
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

GAME_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(GAME_DIR / "lib"))
import zero_sievert as z
import install_queue


def data(tag):
    body = b"GEN8" + tag + bytes(1024 * 1024)
    return b"FORM" + len(body).to_bytes(4, "little") + body


class Installer(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.game = Path(tmp.name) / "game"
        self.vm = self.game / "VM"
        self.vm.mkdir(parents=True)
        self.mods = self.game / "Mods"
        self.mods.mkdir()
        self.content = self.game / "steamapps/workshop/content" / z.APP
        self.content.mkdir(parents=True)
        self.state = self.game / ".zero-sievert/state.json"
        self.state.parent.mkdir()
        self.wine = Path(tmp.name) / "wine"
        self.wine.write_text('#!/bin/sh\ncp "$3" "$7"\nexit 0\n')
        self.wine.chmod(0o755)
        self.applications = Path(tmp.name) / "Applications"
        self.applications.mkdir()
        env = patch.dict(os.environ, SIKARUGIR_APPLICATIONS_DIR=str(self.applications),
                         WINEPREFIX=tmp.name, WINE=str(self.wine),
                         CACHE_DIR=tmp.name, STEAM_USER="", MVK=str(self.wine))
        env.start()
        self.addCleanup(env.stop)

    def sync(self, ids):
        state = json.loads(self.state.read_text()) if self.state.exists() else {}
        z.synchronize(self.game, self.state, state, ids, sync=ids is not None)
        return json.loads(self.state.read_text())

    def mod(self, name, item="1"):
        path = self.content / item
        path.mkdir(exist_ok=True)
        (path / "meta.ini").write_text("name=" + name)
        return path

    def test_names(self):
        marker = self.game / "keep"
        marker.touch()
        for name in (".", "..", "", "../VM", "x/y", "x\\y"):
            self.mod(name)
            with self.assertRaises(ValueError):
                self.sync({"1"})
            self.assertTrue(marker.exists())
        self.mod("Café")
        self.mod("CAFE\u0301", "2")
        with self.assertRaises(ValueError):
            self.sync({"1", "2"})
        self.assertFalse(list(self.mods.iterdir()))

    def test_links_and_unmanaged(self):
        src = self.mod("Local")
        (self.mods / "Local").mkdir()
        with self.assertRaises(ValueError):
            self.sync({"1"})
        (self.mods / "Local").rmdir()
        (self.mods / "Local").symlink_to(self.game)
        with self.assertRaises(ValueError):
            self.sync({"1"})
        (self.mods / "Local").unlink()
        (src / "link").symlink_to(self.game)
        with self.assertRaises(ValueError):
            self.sync({"1"})
        self.mods.rmdir()
        self.mods.symlink_to(self.game)
        with self.assertRaises(ValueError):
            self.sync({"1"})

    def test_vm_conflicts(self):
        link = self.vm / "Mods"
        link.touch()
        with self.assertRaises(ValueError):
            self.sync(set())
        link.unlink()
        link.symlink_to(self.vm)
        with self.assertRaises(ValueError):
            self.sync(set())
        link.unlink()
        link.mkdir()
        (link / "keep").touch()
        with self.assertRaises(ValueError):
            self.sync(set())
        self.assertTrue((link / "keep").exists())

    def test_migration_updates_and_removal(self):
        src = self.mod("New")
        shutil.copytree(src, self.mods / "Old")
        state = self.sync({"1"})
        self.assertEqual(state["mods"]["1"]["folder"], "Old")
        self.mod("Another Name")
        (src / "version").write_text("two")
        self.sync({"1"})
        self.assertEqual((self.mods / "Old/version").read_text(), "two")
        self.assertEqual(list(self.mods.iterdir()), [self.mods / "Old"])
        self.sync(set())
        self.sync(None)
        self.assertFalse((self.mods / "Old").exists())
        self.assertTrue(list(self.state.parent.glob("previous-*/Mods/Old/version")))

    def test_legacy_preferences(self):
        src = self.mod("New")
        shutil.copytree(src, self.mods / "Old")
        z.profile_dir().mkdir(parents=True)
        enabled = z.profile_dir() / "mods_enabled.json"
        order = z.profile_dir() / "mods_order.json"
        enabled.write_text('{"Old":true,"Other":false}')
        order.write_text('["Other","Old"]')
        before = z.tree(z.profile_dir())
        self.sync({"1"})
        self.assertEqual(z.tree(z.profile_dir()), before)
        self.assertEqual([p.name for p in self.mods.iterdir()], ["Old"])

    def test_ambiguous_legacy(self):
        src = self.mod("New")
        for name in ("A", "B"):
            shutil.copytree(src, self.mods / name)
        with self.assertRaisesRegex(ValueError, "Ambiguous"):
            self.sync({"1"})
        self.assertFalse((self.mods / "New").exists())

    def test_offline_local_change(self):
        src = self.mod("A")
        self.sync({"1"})
        src.rename(self.content / "gone")
        self.sync(None)
        (self.mods / "A/manual").touch()
        with self.assertRaises(ValueError):
            self.sync(set())
        self.assertTrue((self.mods / "A/manual").exists())

    def test_qle(self):
        src = self.mod("Q", z.QUEST) / "init.script"
        src.write_text("  let  qle_context= QLE_GetContext( ) -- note")
        self.sync({z.QUEST})
        target = self.mods / "Q/init.script"
        self.assertEqual(target.read_text(), "  qle_context= QLE_GetContext( ) -- note")
        src.write_text(target.read_text())
        self.sync({z.QUEST})
        src.write_text("other")
        with self.assertRaises(ValueError):
            self.sync({z.QUEST})
        self.assertTrue(target.read_text().startswith("  qle_context"))

    def test_quest_confirmation_and_comments(self):
        name = "modal_mods_off.ui"
        source = (b"// GameResume()\r\n"
                  b"if (!ModsFailedToCompile()) { GameResume() }\r\n"
                  b"if (go && !ModsFailedToCompile()) { GameResume() } // continue\r\n")
        result = z.quest_screen(name, source)
        self.assertEqual(result.count(b"UiModRefresh()"), 2)
        self.assertIn(b"if (go && !ModsFailedToCompile()) { UiModRefresh()", result)
        self.assertEqual(result.replace(b"UiModRefresh()\r\nif (!ModsFailedToCompile()) { GameResume() }",
                                        b"GameResume()"), source)
        for extra in (b"GameResume()", b"UiModRefresh()"):
            with self.assertRaises(ValueError):
                z.quest_screen(name, source + extra)

    def test_quest_menu_upgrade(self):
        src = self.mod("Questline Enabler", z.QUEST)
        script = "qle_context = QLE_GetContext()\nQLE_FindSidebarUiPath = func(){}"
        (src / "init.script").write_text(script)
        old = src / "mm_sidebar_saveslots.ui"
        old.write_text("legacy")
        target = self.mods / "Questline Enabler"
        shutil.copytree(src, target)
        with self.assertRaisesRegex(ValueError, "Unrecognized"):
            self.sync({z.QUEST})
        with patch.object(z, "QUEST_SCRIPT", z.hashlib.sha256(script.encode()).hexdigest()), \
             patch.object(z, "QUEST_SIDEBAR", z.hashlib.sha256(old.read_bytes()).hexdigest()):
            with self.assertRaisesRegex(ValueError, "requires"):
                self.sync({z.QUEST})
            ui = self.game / "ZS_vanilla/ui"
            ui.mkdir(parents=True)
            for name, actions in z.QUEST_ACTIONS.items():
                (ui / name).write_text("\n".join(actions))
            other = self.vm / "ZS_vanilla/ui"
            shutil.copytree(ui, other)
            (other / "mm_saves.ui").write_text("different")
            with self.assertRaisesRegex(ValueError, "differ"):
                self.sync({z.QUEST})
            self.assertEqual(z.tree(target), z.tree(src))
            shutil.copy(ui / "mm_saves.ui", other)
            state = self.sync({z.QUEST})
            self.assertFalse((target / old.name).exists())
            self.assertEqual(old.read_text(), "legacy")
            for name in z.QUEST_ACTIONS:
                self.assertIn(f'QLE_ApplyMenu("{name}")', (target / "init.script").read_text())
                self.assertTrue((target / ("qle_" + name)).is_file())
            self.assertEqual(state, self.sync({z.QUEST}))

    def test_rollback(self):
        self.mod("A")
        self.sync({"1"})
        self.mod("B")
        with patch.object(Path, "replace", side_effect=OSError("full")):
            with self.assertRaises(OSError):
                self.sync({"1"})
        self.assertTrue((self.mods / "A").exists())
        self.assertFalse((self.mods / "B").exists())

    def test_status(self):
        status = f"Local workshop items for App {z.APP}: \n Workshop Content folder : x\n"
        end = "Unloading Steam API...OK"
        self.assertEqual(z.subscriptions(status + end), set())
        self.assertEqual(z.subscriptions(status + "- Item 12 : subscribed, updated required\n" + end), {"12"})
        split = "- Item 12 : \nsubscribed, \ninstalled (171618 bytes), \n"
        self.assertEqual(z.subscriptions(status + split + end), {"12"})
        for text in ("", status, status + "new format\n" + end, "ERROR!" + status + end):
            with self.assertRaises(ValueError):
                z.subscriptions(text)
        with self.assertRaises(ValueError):
            self.sync({"12"})

    def cli(self, *args, **overrides):
        env = dict(os.environ, HOME=str(self.game.parent), INSTALL_DIR=str(self.game),
                   STEAM_USER="unused-account", STEAMCMD=str(self.game.parent / "absent"),
                   INSTALL_METALVULKAN="0")
        env.update(overrides)
        return subprocess.run([GAME_DIR / "install.sh", *args],
                              capture_output=True, text=True, env=env)

    def test_sikarugir_preflight(self):
        (self.game / "ZERO Sievert.exe").touch()
        for folder in (self.game, self.vm):
            (folder / "steam_api64.dll").touch()
        app = self.game.parent / "Test.app"
        def run(*args):
            return self.cli("--sikarugir", *args, SIKARUGIR_APP=str(app))
        self.assertIn("Unexpected options", run("--list-mods").stderr)
        self.assertIn("requires --sikarugir", self.cli("--wrapper-only").stderr)
        self.assertIn("single action", run("--wrapper-only", "--mod", "1").stderr)
        self.assertIn("Sikarugir Creator", run().stderr)
        self.assertIn("create the wrapper first", run("--mods-only").stderr)
        self.assertFalse(app.exists())
        app.symlink_to(self.game)
        self.assertIn("Expected a Sikarugir", run().stderr)
        app.unlink()
        app.mkdir()
        self.assertIn("Not a configured", run().stderr)

    def test_sikarugir_shortcut_conflicts(self):
        sdk = z.sikarugir
        shortcut = self.applications / sdk.NAME
        shortcut.mkdir()
        self.assertEqual(sdk.applications_shortcut(self.game), self.game)
        self.assertFalse(shortcut.is_symlink())
        shortcut.rmdir()
        for destination in (self.vm, self.game / "missing"):
            shortcut.symlink_to(destination)
            self.assertEqual(sdk.applications_shortcut(self.game), self.game)
            self.assertEqual(os.readlink(shortcut), str(destination))
            shortcut.unlink()
        with patch.object(Path, "symlink_to", side_effect=PermissionError("denied")) as create:
            self.assertEqual(sdk.applications_shortcut(self.game), self.game)
            create.assert_called_once()
        self.assertFalse(shortcut.is_symlink())

    def test_sikarugir_profile_and_program(self):
        home = self.game.parent
        app = home / "Test.app"
        (self.game / "ZERO Sievert.exe").touch()
        (self.vm / "data.win").write_bytes(data(b"zsmp_game_signature"))
        source = z.profile_dir()
        source.mkdir(parents=True)
        (source / "slot.dat").write_text("initial")
        sdk = z.sikarugir
        shortcut = self.applications / sdk.NAME
        def bootstrap(args, **kwargs):
            if args[0] == "/usr/bin/clang":
                args[-1].write_bytes(b"fake library")
            elif args[0] == "tar":
                wine = args[-1] / "wswine.bundle/bin/wine"
                wine.parent.mkdir(parents=True)
                shutil.copy2(self.wine, wine)
            elif args[-1] == "WSS-wineprefixcreate":
                root = args[0].parents[2]
                (root / sdk.PROFILE).parent.mkdir(parents=True)
                (root / sdk.PREFIX / "user.reg").touch()
            elif args[0] != "codesign":
                self.fail(str(args))
        support = home / "Library/Application Support/Sikarugir"
        contents = support / "Template" / sdk.TEMPLATE / "Contents"
        (contents / "SharedSupport").mkdir(parents=True)
        (contents / "Frameworks").mkdir()
        (contents / "Resources/Scripts").mkdir(parents=True)
        (contents / "MacOS").mkdir()
        (contents / "MacOS/Sikarugir").touch()
        (contents / "Info.plist").write_bytes(plistlib.dumps({}))
        (support / "Engines").mkdir()
        (support / "Engines" / sdk.ENGINE).touch()
        with patch.dict(os.environ, HOME=str(home), SIKARUGIR_APP=str(app)), \
             patch.object(subprocess, "check_output", return_value=""), \
             patch.object(subprocess, "run", side_effect=bootstrap):
            with self.assertRaisesRegex(ValueError, "Missing .*VM/ZERO"):
                with sdk.wrapper(self.game, source, False) as stage:
                    z.configure_wrapper(stage, self.game)
            self.assertFalse(app.exists())
            self.assertFalse(shortcut.is_symlink())
            (self.vm / "ZERO Sievert.exe").touch()
            with sdk.wrapper(self.game, source, False) as stage:
                z.configure_wrapper(stage, self.game)
            self.assertTrue(shortcut.is_symlink())
            self.assertTrue(shortcut.samefile(app))
            inode = shortcut.lstat().st_ino
            info = app / "Contents/Info.plist"
            self.assertEqual(plistlib.loads(info.read_bytes())["Program Name and Path"],
                             "/ZERO Sievert/VM/ZERO Sievert.exe")
            slot = app / sdk.PROFILE / "slot.dat"
            self.assertEqual(slot.read_text(), "initial")
            slot.write_text("progress")
            (self.vm / "data.win").write_bytes(data(b"original"))
            with sdk.wrapper(self.game, source, True) as existing:
                z.configure_wrapper(existing, self.game)
            self.assertEqual(shortcut.lstat().st_ino, inode)
            self.assertEqual(plistlib.loads(info.read_bytes())["Program Name and Path"],
                             "/ZERO Sievert/ZERO Sievert.exe")
            for folder in (self.game, self.vm):
                (folder / "steam_api64.dll").write_text("untouched")
            self.assertEqual(slot.read_text(), "progress")
            self.assertEqual((source / "slot.dat").read_text(), "initial")
            with self.assertRaisesRegex(ValueError, "Not a configured"):
                with sdk.wrapper(self.vm, source, True):
                    self.fail("accepted unrelated game")

        shortcut.unlink()
        (self.game / "mods.json").write_text("invalid selection")
        result = self.cli("--sikarugir", "--wrapper-only", SIKARUGIR_APP=str(app))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"Open {shortcut}", result.stdout)
        self.assertTrue(shortcut.samefile(app))
        self.assertEqual((self.vm / "steam_api64.dll").read_text(), "untouched")
        self.assertEqual(slot.read_text(), "progress")
        (self.mod("Q", z.QUEST) / "init.script").write_text("let qle_context = QLE_GetContext()")
        result = self.cli("--sikarugir", "--mods-only", "--mod", z.QUEST, SIKARUGIR_APP=str(app))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((slot.parent / "installed_mods.json").is_file())
        self.assertFalse((source / "installed_mods.json").exists())

    def test_local_cli(self):
        (self.game / "ZERO Sievert.exe").touch()
        self.mod("Selected")
        self.mod("Unselected", "2")
        result = self.cli("--mods-only", "--mod", "1")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines()[-1], str(GAME_DIR / "launch.sh"))
        self.assertEqual([p.name for p in self.mods.iterdir()], ["Selected"])
        self.assertNotIn("unused-account", self.state.read_text())
        self.assertNotIn("subscriptions", self.state.read_text())
        ids = self.game / "selection.json"
        self.assertEqual(self.cli("--export-mods", ids).returncode, 0)
        self.assertEqual(z.read_selection(ids), {"1"})
        self.assertNotEqual(self.cli("--export-mods", ids).returncode, 0)
        self.assertEqual(self.cli("--mods-only", "--mod", "2").returncode, 0)
        self.assertEqual(self.cli("--mods-only", "--mods", ids).returncode, 0)
        self.assertTrue((self.mods / "Unselected").exists())
        self.assertEqual(self.cli("--mods-only", "--mods", ids, "--sync").returncode, 0)
        self.assertFalse((self.mods / "Unselected").exists())
        self.assertIn("Selected", self.cli("--list-mods").stdout)
        self.assertIn("Unselected", self.cli("--list-cached").stdout)
        self.assertFalse((self.game.parent / "drive_c").exists())

    def test_external_source_and_default_selection(self):
        (self.game / "ZERO Sievert.exe").touch()
        folder = self.game.parent / "items"
        folder.mkdir()
        self.mod("Other").rename(folder / "1")
        (self.game / "mods.json").write_text('[1]')
        result = self.cli("--mods-only", "--source", folder)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.mods / "Other").exists())
        for invalid in ('{"app_id":"9","mods":[]}', '[{"id":".."}]', '["0"]', 'null'):
            (self.game / "mods.json").write_text(invalid)
            self.assertNotEqual(self.cli("--mods-only").returncode, 0)
        self.assertNotEqual(self.cli("--sync").returncode, 0)
        self.assertIn("Missing local IDs", self.cli("--mods-only", "--mod", "99").stderr)
        self.assertEqual(self.cli("--mods-only", "--mod", "1", "--source", folder).returncode, 0)

    def test_optional_actions(self):
        command = self.game.parent / "steamcmd"
        (self.game.parent / "game-login").touch()
        (self.game.parent / "config").mkdir()
        command.write_text("""#!/bin/bash
set -eu
echo "$*" >> CALL_LOG
case "$*" in
  *workshop_download_item*)
    test ! -e "$HOME/game-login"
    test ! -e "$PWD/config"
    test -z "${STEAM_USER:-}"
    test "$PWD" = "$(dirname "$0")" ;;
esac
case "$*" in
  *"+login unused-account +workshop_status 1782120 +quit")
    echo 'Local workshop items for App 1782120:'
    echo ' Workshop Content folder : example'
    echo '- Item 123 : subscribed, updated required'
    echo 'Unloading Steam API...OK' ;;
  *"+login anonymous +workshop_download_item 1782120 123 validate +quit")
    echo 'ERROR! Download item 123 failed (Failure).' ;;
  *"+login anonymous +workshop_download_item 1782120 456 validate +quit")
    dir="$INSTALL_DIR/steamapps/workshop/content/1782120/456"
    mkdir -p "$dir"
    echo name=Download > "$dir/meta.ini"
    echo 'Success. Downloaded item 456 to example' ;;
  *"+login unused-account +app_update 1782120 validate +quit")
    touch "$INSTALL_DIR/steamapps/appmanifest_1782120.acf" ;;
  *) exit 3 ;;
esac
""".replace("CALL_LOG", shlex.quote(str(self.game.parent / "calls"))))
        command.chmod(0o755)
        def run(*args):
            return self.cli(*args, STEAMCMD=str(command))
        calls = self.game.parent / "calls"
        self.assertIn("Supply Windows files", run().stderr)
        self.assertFalse(calls.exists())
        (self.game / "ZERO Sievert.exe").touch()
        self.assertEqual(run("--mods-only").returncode, 0)
        self.assertFalse(calls.exists())
        before = self.state.read_bytes()
        ids = self.game.parent / "ids.json"
        self.assertEqual(run("--import-subscriptions", ids).returncode, 0)
        self.assertEqual(z.read_selection(ids), {"123"})
        self.assertEqual(self.state.read_bytes(), before)
        self.assertNotIn("app_update", calls.read_text())
        self.assertIn("Anonymous download incomplete", run("--mods-only", "--mod", "123", "--download").stderr)
        self.assertEqual(self.state.read_bytes(), before)
        self.assertEqual(run("--mods-only", "--mod", "456", "--download").returncode, 0)
        self.assertTrue((self.mods / "Download").exists())
        self.assertEqual(run("--download-depot").returncode, 0)
        self.assertEqual(len(calls.read_text().splitlines()), 4)
        self.assertNotIn("unused-account", self.state.read_text())

    def test_authenticated_download_by_id(self):
        (self.game / "ZERO Sievert.exe").touch()
        command = self.game.parent / "steamcmd"
        (self.game.parent / "game-login").touch()
        (self.game.parent / "config").mkdir()
        calls = self.game.parent / "calls"
        command.write_text("""#!/bin/bash
set -eu
printf '%s\\n' "$@" >> CALL_LOG
test ! -e "$HOME/game-login"
test ! -e "$PWD/config"
test "$PWD" = "$(dirname "$0")"
if [ -n "${STEAM_USER:-}" ]; then exit 5; fi
for id in 123 789; do
    dir="$INSTALL_DIR/steamapps/workshop/content/1782120/$id"
    mkdir -p "$dir"
    echo "name=Download$id" > "$dir/meta.ini"
    echo "Success. Downloaded item $id to example"
done
""".replace("CALL_LOG", shlex.quote(str(self.game.parent / "calls"))))
        command.chmod(0o755)
        self.mod("Already cached", "456")
        ids = self.game.parent / "mods.json"
        ids.write_text('["456", "789", "123"]')
        args = ["--mods-only", "--mods", ids, "--mod", "123", "--download", "--auth"]
        def run(user):
            return self.cli(*args, STEAMCMD=str(command), STEAM_USER=user)
        for invalid in ("", "anonymous", "+workshop_status", "user password"):
            self.assertIn("requires a Steam account", run(invalid).stderr)
        self.assertIn("--auth requires --download", self.cli("--mod", "123", "--auth").stderr)
        self.assertFalse(calls.exists())
        proc = run("test_user")
        self.assertEqual(proc.returncode, 0, proc.stderr)
        library = Path(calls.read_text().splitlines()[3])
        self.assertEqual(library.parent.parent, self.content.resolve())
        self.assertFalse(library.exists())
        expected = ["+@sSteamCmdForcePlatformType", "windows", "+force_install_dir",
                    str(library), "+login", "test_user",
                    "+workshop_download_item", z.APP, "123", "validate",
                    "+workshop_download_item", z.APP, "789", "validate", "+quit"]
        self.assertEqual(calls.read_text().splitlines(), expected)
        self.assertNotIn("test_user", self.state.read_text())
        self.assertEqual(set(json.loads(self.state.read_text())["mods"]), {"123","456","789"})
        self.assertEqual(run("").returncode, 0)
        self.assertEqual(calls.read_text().splitlines(), expected)
        previous = self.state.read_bytes()
        ids.write_text('["999"]')
        self.assertIn("Authenticated download incomplete", run("test_user").stderr)
        self.assertEqual(previous, self.state.read_bytes())
        self.assertEqual(calls.read_text().count("+login"), 2)

    def test_no_manifest_required(self):
        self.setup_plus()
        self.build.unlink()
        first = self.sync({z.PLUS})
        self.assertIsNone(first["patch"]["build"])
        self.assertEqual(first, self.sync({z.PLUS}))

    def setup_plus(self):
        self.active = self.vm / "data.win"
        self.active.write_bytes(data(b"first"))
        (self.vm / "ZERO Sievert.exe").touch()
        self.build = self.game / f"steamapps/appmanifest_{z.APP}.acf"
        self.build.write_text('"buildid" "1"')
        src = self.mod("ZS+", z.PLUS)
        (src / "Windows").mkdir()
        with zipfile.ZipFile(src / "Windows/UTMT_CLI_v0.9.2.0-Windows.zip", "w") as archive:
            archive.writestr("UndertaleModCli.exe", "test")
        (src / "patch").mkdir()
        self.script = src / "patch/zsmp_patch_vm.csx"
        self.script.write_text("one")
        self.wine.write_text("""#!/usr/bin/env python3
from pathlib import Path
import sys
body = Path(sys.argv[3]).read_bytes()[8:] + b'zsmp_game_signature' + Path(sys.argv[5]).read_bytes()
Path(sys.argv[7]).write_bytes(b'FORM'+len(body).to_bytes(4,'little')+body)
""")

    def test_discover_lifecycle(self):
        self.setup_plus()
        with self.assertRaisesRegex(ValueError, "Install ZS"):
            z.discover(self.game, self.state, {}, False)
        state = self.sync({z.PLUS})
        original = self.active.read_bytes()
        z.discover(self.game, self.state, state, False)
        installed = self.active.read_bytes()
        self.assertNotEqual(installed, original)
        with patch.object(subprocess, "run", side_effect=AssertionError):
            updated = self.sync(None)
            z.discover(self.game, self.state, updated, False)
        with self.assertRaisesRegex(ValueError, "Remove Discover"):
            self.sync({z.PLUS})
        self.active.write_bytes(installed.replace(b"first", b"other"))
        with self.assertRaisesRegex(ValueError, "VM changed"):
            z.discover(self.game, self.state, updated, True)
        self.active.write_bytes(installed)
        backup = next(self.state.parent.glob("before-discover-*.win"))
        backup.write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "backup missing or changed"):
            z.discover(self.game, self.state, updated, True)
        backup.write_bytes(original)
        z.discover(self.game, self.state, updated, True)
        self.assertEqual(self.active.read_bytes(), original)
        self.assertEqual(json.loads(self.state.read_text()), state)
        with self.assertRaisesRegex(ValueError, "No managed"):
            z.discover(self.game, self.state, state, True)
        self.active.write_bytes(installed)
        with self.assertRaisesRegex(ValueError, "Untracked Discover"):
            z.discover(self.game, self.state, state, False)

    def test_discover_rejects_unchanged_output(self):
        self.setup_plus()
        state = self.sync({z.PLUS})
        original = self.active.read_bytes()
        self.wine.write_text('#!/bin/sh\ncp "$3" "$7"\n')
        with self.assertRaisesRegex(ValueError, "patch rejected"):
            z.discover(self.game, self.state, state, False)
        self.assertEqual(original, self.active.read_bytes())
        self.assertEqual(json.loads(self.state.read_text()), state)
        self.assertIn("Use --sikarugir", self.cli("--discover", "--mod", "123").stderr)

    def test_discover_queue(self):
        app = self.game / "Wrapper.app"
        queue = app / z.sikarugir.PROFILE / "discover_queue.json"
        queue.parent.mkdir(parents=True)
        queue.write_text(json.dumps([z.PLUS]))
        with self.assertRaisesRegex(ValueError, "already required for Discover"):
            install_queue.install_queue(app)
        queue.write_text('["123","456"]')
        with patch("builtins.input", return_value="n"):
            install_queue.install_queue(app)
        self.assertTrue(queue.exists())
        with patch("builtins.input", side_effect=["y"]), patch.object(
                subprocess, "run", side_effect=subprocess.CalledProcessError(1, "installer")) as call:
            with self.assertRaises(subprocess.CalledProcessError):
                install_queue.install_queue(app)
            self.assertNotIn("--auth", call.call_args[0][0])
        self.assertTrue(queue.exists())
        with patch("builtins.input", side_effect=["y"]), patch.object(subprocess, "run") as call:
            install_queue.install_queue(app)
            self.assertEqual(call.call_args[0][0][1:], ["--sikarugir", "--mods-only", "--download",
                             "--mod", "123", "--mod", "456"])
            self.assertEqual(call.call_args[1]["env"]["STEAM_USER"], "")
        self.assertFalse(queue.exists())

    def test_patch_lifecycle(self):
        self.setup_plus()
        first = self.sync({z.PLUS})
        with patch.object(subprocess, "run", side_effect=AssertionError):
            self.assertEqual(first, self.sync({z.PLUS}))
        self.script.write_text("two")
        self.sync({z.PLUS})
        self.assertTrue(self.active.read_bytes().endswith(b"two"))
        self.build.write_text('"buildid" "2"')
        with self.assertRaises(ValueError):
            self.sync({z.PLUS})
        self.active.write_bytes(data(b"second"))
        self.sync({z.PLUS})
        self.assertIn(b"second", self.active.read_bytes())
        self.sync(set())
        self.assertEqual(self.active.read_bytes(), data(b"second"))

    def test_vm_rollback(self):
        self.setup_plus()
        real = Path.replace
        def fail_state(path, target):
            if target == self.state:
                raise OSError("full")
            return real(path, target)
        with patch.object(Path, "replace", fail_state):
            with self.assertRaises(OSError):
                self.sync({z.PLUS})
        self.assertEqual(self.active.read_bytes(), data(b"first"))

    def test_patcher_exit_and_bad_output(self):
        self.setup_plus()
        self.wine.write_text(self.wine.read_text() + "sys.exit(7)\n")
        with self.assertRaisesRegex(ValueError, "exit 7"):
            self.sync({z.PLUS})
        self.wine.write_text('#!/bin/sh\ncp "$3" "$7"\n')
        with self.assertRaises(ValueError):
            self.sync({z.PLUS})
        self.wine.write_text('#!/bin/sh\necho zsmp_game_signature > "$7"\n')
        with self.assertRaises(ValueError):
            self.sync({z.PLUS})
        self.assertEqual(self.active.read_bytes(), data(b"first"))

    def test_legacy_and_damaged_backup(self):
        self.setup_plus()
        self.active.write_bytes(data(b"zsmp_game_signature"))
        self.assertIsNone(self.sync({z.PLUS})["patch"])
        self.assertEqual(self.active.read_bytes(), data(b"zsmp_game_signature"))
        self.active.write_bytes(data(b"first"))
        self.sync({z.PLUS})
        next(self.state.parent.glob("vanilla-*")).write_bytes(b"bad")
        with self.assertRaises(ValueError):
            self.sync({z.PLUS})

    def test_shell_and_dll_backups(self):
        root = Path(os.environ["CACHE_DIR"]) / "gbe_fork/extract/release"
        for file in ("regular/x64/steam_api64.dll", "steamclient_experimental/steamclient_loader_x64.exe",
                     "tools/generate_interfaces/generate_interfaces_x64.exe"):
            (root / file).parent.mkdir(parents=True)
            (root / file).write_text("replacement")
        self.wine.write_text('#!/bin/sh\ncp "$2" steam_interfaces.txt\n')
        (self.game / "ZERO Sievert.exe").touch()
        for path in (self.game, self.vm):
            (path / "steam_api64.dll").write_text(path.name)
        env = dict(os.environ, INSTALL_DIR=str(self.game), INSTALL_METALVULKAN="0",
                   STEAM_USER="unused-account", HOME=str(self.game.parent), STEAMCMD="/absent")
        cmd = [GAME_DIR / "install.sh"]
        def run():
            return subprocess.run(cmd, env=env, capture_output=True, text=True)
        self.assertIn("Missing MoltenVK", run().stderr)
        # Put the fake Wine executable under a private bin directory.
        binary = self.wine.parent / "bin/wine"
        binary.parent.mkdir()
        shutil.copy2(self.wine, binary)
        env["WINE"] = str(binary)
        for file in ("lib/wine/x86_64-unix/metalvulkan/libMoltenVK.dylib", "drive_c/windows/system32/d3d11.dll"):
            path = self.wine.parent / file
            path.parent.mkdir(parents=True)
            path.touch()
        for version in ("replacement", "upgrade", "upgrade"):
            (root / "regular/x64/steam_api64.dll").write_text(version)
            proc = run()
            self.assertEqual(proc.returncode, 0, proc.stderr)
        for path in (self.game, self.vm):
            backup = self.game / "_steam_api_backup" / path.relative_to(self.game) / "steam_api64.dll.original"
            self.assertEqual(backup.read_text(), path.name)
            self.assertEqual((path / "steam_settings/steam_interfaces.txt").read_text(), path.name)
        config = self.vm / "steam_settings/configs.user.ini"
        self.assertIn("account_name=Player", config.read_text())
        config.write_text("custom")
        self.assertEqual(run().returncode, 0)
        self.assertEqual(config.read_text(), "custom")
        backup.unlink()
        proc = run()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Original backup unavailable", proc.stdout)
        self.assertFalse(backup.exists())
        (self.vm / "steam_settings/steam_interfaces.txt").unlink()
        self.assertIn("Missing original", run().stderr)
