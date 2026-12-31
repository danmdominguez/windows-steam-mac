import os
import plistlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "lib"))
import sikarugir
import sikarugir_tools as tools


class SetupTools(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir, Path.cwd())
        self.root = Path(tmp.name) / "Game %name% & mods"
        self.root.mkdir()
        os.chdir(self.root)
        self.drive = self.root / tools.PREFIX / "drive_c"
        self.drive.mkdir(parents=True)
        (self.root / "Contents/Frameworks").mkdir()
        mode = patch.dict(os.environ, SIKARUGIR_AUDIO="follow")
        mode.start()
        self.addCleanup(mode.stop)
        self.args = ["generate_interfaces_x64.exe", "steam_api64.dll"]
        for path in self.args:
            Path(path).write_bytes(b"fixture")

    def launch(self, code, output, launcher=0):
        def command(argv, **kwargs):
            job, = self.drive.glob("zsjob-*")
            batch = (self.drive / "zs-setup.bat").read_text()
            self.assertNotIn(str(self.root), batch)
            self.assertIn(job.name, batch)
            self.assertNotIn("WINE", kwargs["env"])
            if code is not None:
                (job / "status.txt").write_text(code)
            if output is not None:
                (job / "steam_interfaces.txt").write_bytes(output)
            return subprocess.CompletedProcess(argv, launcher)
        return patch.object(subprocess, "run", side_effect=command)

    def test_launcher_and_tool_must_succeed_and_produce_output(self):
        for status, output, launcher in [(None, b"a", 0), ("1", b"a", 0), ("0", b"a", 1),
                                         ("0", None, 0), ("0", b"", 0)]:
            with self.launch(status, output, launcher), self.assertRaises(ValueError):
                tools.run(self.root, self.args)
            self.assertFalse(Path("steam_interfaces.txt").exists())
        with self.launch("0", b"interfaces"):
            tools.run(self.root, self.args)
        self.assertEqual(Path("steam_interfaces.txt").read_bytes(), b"interfaces")

    def test_failed_sign_restores_original_settings(self):
        info = self.root / "Contents/Info.plist"
        original = plistlib.dumps({"Program Name and Path": "/old.exe"}, fmt=plistlib.FMT_BINARY)
        info.write_bytes(original)
        library = self.root / "Contents/Frameworks" / sikarugir.AUDIO_LIBRARY
        failure = subprocess.CalledProcessError(1, ["codesign"])
        def build(source, destination):
            destination.write_bytes(b"new")
        with patch.object(sikarugir, "build_audio", side_effect=build), \
             patch.object(sikarugir, "sign", side_effect=failure):
            for existing in (False, True):
                if existing:
                    library.write_bytes(b"previous")
                with self.assertRaises(subprocess.CalledProcessError):
                    sikarugir.configure(self.root, "/new.exe")
                self.assertEqual(info.read_bytes(), original)
                self.assertEqual(library.exists(), existing)
                if existing:
                    self.assertEqual(library.read_bytes(), b"previous")
        with patch.object(sikarugir, "build_audio", side_effect=failure), self.assertRaises(subprocess.CalledProcessError):
            sikarugir.configure(self.root, "/new.exe")
        self.assertEqual(info.read_bytes(), original)
        self.assertEqual(library.read_bytes(), b"previous")

    def test_audio_upgrade_repeat_and_opt_out(self):
        info = self.root / "Contents/Info.plist"
        game = "/game.exe"
        settings = {"Program Name and Path": game, "CLI Custom Commands": "export EXAMPLE=123"}
        info.write_bytes(plistlib.dumps(settings))
        library = self.root / "Contents/Frameworks" / sikarugir.AUDIO_LIBRARY
        def build(source, destination):
            destination.write_bytes(b"example")
        with patch.object(sikarugir, "build_audio", side_effect=build) as compiler, \
             patch.object(sikarugir, "sign") as sign:
            sikarugir.configure(self.root, game)
            sikarugir.configure(self.root, game)
            self.assertEqual(compiler.call_count, 1)
            self.assertEqual(sign.call_count, 1)
            commands = plistlib.loads(info.read_bytes())["CLI Custom Commands"]
            self.assertEqual(commands.splitlines(), ["export EXAMPLE=123", sikarugir.AUDIO_COMMAND])
            self.assertTrue(library.exists())
            os.environ["SIKARUGIR_AUDIO"] = "invalid"
            with self.assertRaisesRegex(ValueError, "follow or stock"):
                sikarugir.configure(self.root, game)
            os.environ["SIKARUGIR_AUDIO"] = "stock"
            sikarugir.configure(self.root, game)
            del os.environ["SIKARUGIR_AUDIO"]
            sikarugir.configure(self.root, game)
            self.assertFalse(library.exists())
            self.assertEqual(plistlib.loads(info.read_bytes())["CLI Custom Commands"], "export EXAMPLE=123")

    def test_setup_runtime_restores_environment_on_failure(self):
        with patch.dict(os.environ, WINE="/unavailable"):
            previous = dict(os.environ)
            with self.assertRaisesRegex(RuntimeError, "stop"):
                with sikarugir.setup_runtime(self.root):
                    runner = Path(os.environ["WINE"])
                    self.assertEqual(runner.resolve(), Path(tools.__file__).resolve())
                    self.assertTrue(os.access(runner, os.X_OK))
                    temporary = Path(os.environ["ZS_TOOLS_APP"]).parent
                    self.assertTrue(temporary.exists())
                    raise RuntimeError("stop")
            self.assertEqual(previous, dict(os.environ))
            self.assertFalse(temporary.exists())

    def test_patch_paths_and_unknown_command(self):
        job = self.drive / "job"
        job.mkdir()
        with self.assertRaises(ValueError):
            tools.stage(job, ["other.exe"])
        args = ["tool/UndertaleModCli.exe", "load", "base file.win", "-s",
                "mod/patch/zsmp_patch_vm.csx", "-o", "patched file.win", "-f"]
        Path(args[2]).write_bytes(b"vanilla")
        command, result, dest = tools.stage(job, args)
        self.assertEqual((job / "base.win").read_bytes(), b"vanilla")
        self.assertNotIn(args[2], command)
        self.assertEqual(result, "result.win")
        self.assertEqual(dest, Path(args[6]))
