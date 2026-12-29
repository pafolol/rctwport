import os
from pathlib import Path
import plistlib
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

import launcher


class LauncherTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_backup_keeps_multi_file_saves_and_skips_working_files(self):
        saves = self.root / "Saves"
        files = {
            "park.header": b"header",
            "park.terrain": b"terrain",
            "StoryMissions/mission.data": b"story",
            "AutosaveTemp/partial.data": b"partial",
        }
        for name, payload in files.items():
            file = saves / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(payload)
        (saves / "link").symlink_to(saves / "park.header")
        target = launcher.backup(saves, self.root / "backups")
        with ZipFile(target) as archive:
            self.assertEqual(set(archive.namelist()), {
                "Saves/park.header", "Saves/park.terrain", "Saves/StoryMissions/mission.data",
            })
            self.assertEqual(archive.read("Saves/park.terrain"), b"terrain")

    def test_changed_save_does_not_publish_a_backup(self):
        saves = self.root / "Saves"
        saves.mkdir()
        (saves / "park").write_bytes(b"data")
        before = launcher.save_inventory(saves)
        destination = self.root / "backups"
        with patch.object(launcher, "save_inventory", side_effect=[before, {}]):
            with self.assertRaisesRegex(RuntimeError, "changed during backup"):
                launcher.backup(saves, destination)
        self.assertEqual(list(destination.iterdir()), [])

    def test_no_save_has_no_backup(self):
        self.assertIsNone(launcher.backup(self.root / "missing", self.root / "backups"))

    def test_backend_switch_preserves_other_settings(self):
        path = self.root / "Info.plist"
        path.write_bytes(plistlib.dumps({"Unrelated": 42, "DXVK": 1}))
        with patch.object(launcher, "CONTENTS", self.root):
            launcher.wrapper_config("dxmt", "-applaunch 282560", True, "server")
        result = plistlib.loads(path.read_bytes())
        self.assertEqual(result["Unrelated"], 42)
        self.assertEqual((result["DXMT"], result["D3DMETAL"], result["DXVK"]), (1, 0, 0))
        self.assertEqual((result["WINEMSYNC"], result["WINEESYNC"]), (0, 0))
        self.assertIn("+loaddll", result["WINEDEBUG"])
        self.assertEqual(result["Program Flags"], "-applaunch 282560")

    def test_loader_only_touches_the_copy_and_can_be_disabled(self):
        game = self.root / "copy"
        game.mkdir()
        exe = game / launcher.EXE
        exe.write_bytes(b"original executable")
        package = self.root / "loader.zip"
        with ZipFile(package, "w") as archive:
            archive.writestr("winhttp.dll", "proxy")
            archive.writestr("BepInEx/core/BepInEx.Preloader.dll", "preloader")
            archive.writestr("doorstop_config.ini", "[General]\nenabled=true")
        with patch.multiple(launcher, GAME=game, KNOWN_BUILD={launcher.EXE: launcher.sha256(exe)},
                            DIAGNOSTICS=self.root / "missing.dll"):
            with patch.object(launcher, "asset", return_value=package), patch.object(launcher, "wine") as wine, \
                    patch.object(launcher, "wait_for_wine"):
                launcher.community(True)
                self.assertTrue((game / "winhttp.dll").exists())
                self.assertIn(launcher.EXE, wine.call_args.args[2])
                launcher.community(False)
                self.assertFalse((game / "winhttp.dll").exists())
                launcher.community(True)
        self.assertEqual(exe.read_bytes(), b"original executable")
        self.assertEqual((game / "winhttp.dll").read_text(), "proxy")
        config = game / "BepInEx/config/BepInEx.cfg"
        self.assertIn("Method = Internal_SceneLoaded", config.read_text())

    def test_loader_migrates_the_original_entrypoint(self):
        path = self.root / "BepInEx/config/BepInEx.cfg"
        path.parent.mkdir(parents=True)
        path.write_text("[Preloader.Entrypoint]\nAssembly = UnityEngine.dll\n"
                        "Type = Application\nMethod = .cctor\n"
                        "[Logging]\nConsoleEnabled = true\n")
        launcher.configure_bepinex_entrypoint(self.root)
        result = path.read_text()
        self.assertIn("Type = SceneManager\nMethod = Internal_SceneLoaded", result)
        self.assertIn("[Logging]\nConsoleEnabled = true", result)

    def test_unrecognized_assembly_does_not_stage_loader(self):
        game = self.root / "copy"
        game.mkdir()
        (game / launcher.EXE).write_bytes(b"unknown")
        with patch.multiple(launcher, GAME=game, KNOWN_BUILD={launcher.EXE: "expected"}):
            with patch.object(launcher, "asset") as asset:
                with self.assertRaisesRegex(RuntimeError, "does not recognize"):
                    launcher.community(True)
                asset.assert_not_called()

    def test_collector_ignores_stale_logs(self):
        run = self.root / "runs/session"
        run.mkdir(parents=True)
        metadata = run / "run.json"
        metadata.write_text("{}")
        os.utime(metadata, (20, 20))
        game = self.root / "game"
        game.mkdir()
        stale = game / "output_log.txt"
        stale.write_text("stale")
        os.utime(stale, (10, 10))
        profile = self.root / "users/Sikarugir/AppData/LocalLow/Nvizzio Creations/Rollercoaster Tycoon World"
        profile.mkdir(parents=True)
        (profile / "output_log.txt").write_text("fresh")
        (profile / "Logs").mkdir()
        (profile / "Logs/run.log").write_text("game diagnostics")
        with patch.multiple(launcher, GAME=game, PROFILE=profile,
                            STEAM=self.root / "steam", CONTENTS=self.root, DRIVE=self.root):
            launcher.collect(run)
        self.assertEqual((run / "unity-output_log-0.txt").read_text(), "fresh")
        self.assertEqual((run / "game-0-run.log").read_text(), "game diagnostics")
        self.assertFalse((run / "unity-game-directory.log").exists())


if __name__ == "__main__":
    unittest.main()
