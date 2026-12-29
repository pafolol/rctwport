#!/usr/bin/env python3
"""Compile and run the save-worker regression in a disposable Wine prefix."""

import argparse
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import launcher

PASS = "PASS: original Unity save worker reports its failure to the main-thread waiter."


def verify(source):
    engine = launcher.SUPPORT / "wine/bin"
    if not (engine / "wine").is_file():
        raise RuntimeError("Run launcher.py prepare before the Unity regression.")
    subprocess.run([launcher.ROOT / "tools/build-patches.sh", source / launcher.DATA / "Managed",
                    "Regression"], check=True)
    plugin = launcher.ROOT / "patches/bin/Regression/net35/Rctw.Diagnostics.dll"

    run = launcher.LOCAL / "logs" / f"regression-{launcher.stamp()}"
    run.mkdir(parents=True)
    print(f"Regression logs: {run}", flush=True)
    with tempfile.TemporaryDirectory(dir=launcher.LOCAL) as folder:
        prefix = Path(folder) / "prefix"
        launcher.create_prefix(prefix, run / "wineboot.log")
        drive = prefix / "drive_c"
        game = drive / "RCTW"
        subprocess.run(["/bin/cp", "-cR", source, game], check=True)
        launcher.community(True, game=game, prefix=prefix, plugin=plugin)
        config = game / "BepInEx/config"
        config.mkdir(exist_ok=True)
        (config / "rctw.community.diagnostics.cfg").write_text(
            "[Diagnostics]\nHarmonySmokeTest = true\n\n[Experimental]\nSaveWorkerFailureHandoff = true\n"
        )
        engine_log = drive / "unity-regression.log"
        loader_log = game / "BepInEx/LogOutput.log"
        env = launcher.wine_env(prefix)
        with (run / "wine.log").open("wb") as output:
            process = subprocess.Popen(
                [engine / "wine", game / launcher.EXE, "-batchmode", "-nographics",
                 "-logFile", "C:/unity-regression.log"],
                cwd=game, env=env, stdout=output, stderr=subprocess.STDOUT,
            )
            passed = False
            try:
                deadline = time.monotonic() + 45
                while time.monotonic() < deadline:
                    if loader_log.is_file() and PASS in loader_log.read_text(errors="replace"):
                        passed = True
                        break
                    if process.poll() is not None or any(game.glob("*/error.log")):
                        break
                    time.sleep(0.25)
            finally:
                subprocess.run([engine / "wineserver", "-k"], env=env, check=False, timeout=10)
                process.wait(timeout=10)
                for log in [engine_log, loader_log, *game.glob("*/error.log"), *game.glob("*/crash.dmp")]:
                    if log.is_file():
                        shutil.copy2(log, run / log.name)
    if not passed:
        raise RuntimeError(f"Unity regression did not pass. See {run}")
    print(PASS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=launcher.ORIGINAL)
    try:
        verify(parser.parse_args().source.expanduser().resolve())
    except (RuntimeError, OSError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
