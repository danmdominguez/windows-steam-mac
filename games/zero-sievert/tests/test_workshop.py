import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import worker as w


class Workshop(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.game = self.root / "game"
        self.profile = self.root / "profile"
        for folder in ["Mods", "VM", ".zero-sievert"]:
            (self.game / folder).mkdir(parents=True)
        (self.game / ".zero-sievert/state.json").write_text('{"mods":{}}')
        self.profile.mkdir()
        self.marker = self.profile / "zs_menu.txt"
        self.marker.touch()
        self.session = self.root / "Library/Application Support/windows-steam-mac/Workshop" / w.z.APP
        self.session.mkdir(parents=True)
        self.runtime = self.session / "client"
        self.runtime.mkdir()
        self.binary = self.runtime / "steamcmd.sh"
        self.binary.write_text("""#!/bin/bash
set -eu
[[ "$HOME" -ef "$PWD/../home" ]] || exit 4
[[ "$1" == "+login" ]] && exit 0
[[ "$5 $6 $7 $8 $9" == "+login player +workshop_download_item 1782120 123" ]] || exit 5
[[ -z "${STEAM_USER:-}" ]] || exit 7
dir="$4/steamapps/workshop/content/1782120/123"
mkdir -p "$dir"
echo 'name=Sample' > "$dir/meta.ini"
echo 'Success. Downloaded item 123 to example'
""")
        self.binary.chmod(0o700)
        session = patch.object(w, "SESSION", self.session)
        session.start()
        self.addCleanup(session.stop)
        self.status = []

    def install(self, item="123"):
        w.install(self.game, self.profile, item, self.status.append)

    def test_sign_in_and_download(self):
        original = subprocess.run
        def run(args, **kwargs):
            if args[0] == "/usr/bin/open":
                with patch.object(w, "account_name", return_value="player"):
                    w.login()
                return
            return original(args, **kwargs)
        with patch.object(subprocess, "run", side_effect=run), patch.dict(os.environ, STEAM_USER="other"):
            self.install()
        self.assertEqual((self.session / "account").read_text(), "player")
        self.assertTrue((self.game / "Mods/Sample/meta.ini").exists())
        self.assertNotIn("player", (self.game / ".zero-sievert/state.json").read_text())
        with self.assertRaisesRegex(ValueError, "Already present"):
            self.install()
        with self.assertRaisesRegex(ValueError, "Update ZS"):
            self.install(w.z.PLUS)
        with self.assertRaisesRegex(ValueError, "Invalid Workshop"):
            self.install("../123")

    def test_saved_session_and_invalid_login(self):
        account = self.session / "account"
        account.write_text("player")
        self.install()
        self.assertNotIn("Sign in", str(self.status))
        with self.assertRaisesRegex(ValueError, "sign-in"):
            self.install("456")
        self.assertFalse(account.exists())
        (self.session / "pending").write_text("login-test")
        (self.session / "login-test").mkdir()
        with patch.object(w, "account_name", return_value="+login"):
            with self.assertRaisesRegex(ValueError, "Invalid account"):
                w.login()

    def test_no_partial_download_or_overwrite(self):
        account = self.session / "account"
        account.write_text("player")
        self.binary.write_text("#!/bin/sh\necho 'Downloading item 123 ...'\necho 'ERROR!'\n")
        with self.assertRaisesRegex(ValueError, "could not download"):
            self.install()
        self.assertTrue(account.is_file())
        self.assertFalse((w.z.content_dir(self.game) / "123").exists())
        self.binary.write_text("#!/bin/sh\necho 'Success. Downloaded item 123 to example'\n")
        with self.assertRaisesRegex(ValueError, "no mod files"):
            self.install()
        src = w.z.content_dir(self.game) / "123"
        src.mkdir()
        (src / "meta.ini").write_text("name=Sample")
        self.install()
        state_file = self.game / ".zero-sievert/state.json"
        (src / "init.script").write_text("changed")
        with self.assertRaisesRegex(ValueError, "replacing"):
            w.z.synchronize(self.game, state_file, json.loads(state_file.read_text()), {"123"}, new_only=True)
        self.assertFalse((self.game / "Mods/Sample/init.script").exists())

    def test_game_quit_during_login(self):
        with patch.object(w.os, "getppid", side_effect=[1234, 1]), patch.object(subprocess, "run") as opened:
            with self.assertRaisesRegex(ValueError, "canceled"):
                self.install()
        opened.assert_called_once()
        self.assertTrue(w.active(self.profile))
        self.assertFalse((self.session / "pending").exists())
        self.assertFalse(list(self.session.glob("login-*")))

    def test_exit_during_login_or_download(self):
        app = self.root / "Test.app"
        link = app / w.sikarugir.LINK
        link.parent.mkdir(parents=True)
        link.symlink_to(self.game)
        profile = app / w.sikarugir.PROFILE
        profile.parent.mkdir(parents=True)
        profile.symlink_to(self.profile)
        marker = self.runtime / "started"
        self.binary.write_text("""#!/bin/bash
trap '' TERM
echo $$ > started
sleep 15
""")
        status = self.profile / "zs_status.json"
        request = self.profile / "zs_request.json"
        # Replace only Launch Services. Run the Terminal entry point with a private HOME.
        script = r"""
import sys, subprocess, threading
from pathlib import Path
import worker
def prompt(args, **kwargs):
    assert args[0] == "/usr/bin/open"
    with subprocess.Popen([sys.executable, "-I", "-B", worker.__file__, "login"],
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE) as child:
        while child.stdout.read(1) != b":":
            if child.poll() is not None:
                raise RuntimeError("prompt exited")
        if sys.argv[2] == "guard":
            child.stdin.write(b"player\n")
            child.stdin.flush()
        (worker.SESSION / "prompt").touch()
        child.wait(timeout=5)
def launch(*args, **kwargs):
    threading.Thread(target=prompt, args=args, kwargs=kwargs).start()
subprocess.run = launch
worker.serve(Path(sys.argv[1]))
"""
        for mode in ("username", "guard", "download"):
            with self.subTest(mode=mode):
                if mode == "download":
                    (self.session / "account").write_text("player")
                for path in (marker, status, self.session / "prompt"):
                    path.unlink(missing_ok=True)
                self.marker.touch()
                request.write_text(json.dumps(dict(token="123-4", item="123")))
                with subprocess.Popen([sys.executable, "-B", "-c", script, str(app), mode],
                                      cwd=w.HERE, env=dict(os.environ, HOME=str(self.root)),
                                      stderr=subprocess.PIPE) as worker:
                    try:
                        ready = self.session / "prompt" if mode == "username" else marker
                        for _ in range(100):
                            if ready.exists() and ready.stat().st_size >= (0 if mode == "username" else 1):
                                break
                            if status.exists() and json.loads(status.read_text())["phase"] == "error":
                                self.fail(status.read_text())
                            if worker.poll() is not None:
                                self.fail(worker.stderr.read())
                            self.marker.touch()
                            time.sleep(.05)
                        self.assertTrue(ready.exists())
                        os.utime(self.marker, (1, 1))
                        errors = worker.communicate(timeout=4)[1]
                        self.assertEqual(worker.returncode, 0, errors)
                        self.assertNotIn(b"Traceback", errors)
                    finally:
                        if worker.poll() is None:
                            worker.kill()
                self.assertEqual(json.loads(status.read_text())["phase"], "error")
                self.assertIn("canceled", json.loads(status.read_text())["note"])
                self.assertFalse((self.session / "pending").exists())
                self.assertEqual((self.session / "account").exists(), mode == "download")
                if marker.exists():
                    with self.assertRaises(ProcessLookupError):
                        os.kill(int(marker.read_text()), 0)
                self.assertFalse((self.game / "Mods/Sample").exists())
