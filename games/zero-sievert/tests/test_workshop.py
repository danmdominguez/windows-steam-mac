import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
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
        self.session = self.root / "private"
        self.session.mkdir()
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
                with patch("builtins.input", return_value="player"):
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
        with patch("builtins.input", return_value="+login"):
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
