#!/usr/bin/env python3
"""Isolated macOS launcher for an owned Steam copy of RCTW."""

import argparse
import fcntl
import hashlib
import json
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from zipfile import ZIP_DEFLATED, ZipFile

ROOT = Path(__file__).resolve().parent
LOCAL = ROOT / ".local"
RUNTIME = LOCAL / "runtime"
WRAPPER = RUNTIME / "RCTW Wine.app"
CONTENTS = WRAPPER / "Contents"
LAUNCH = CONTENTS / "MacOS/Sikarugir"
SUPPORT = CONTENTS / "SharedSupport"
PREFIX = SUPPORT / "prefix"
DRIVE = PREFIX / "drive_c"
STEAM = DRIVE / "Program Files (x86)/Steam"
NAME = "RollerCoaster Tycoon World"
EXE = NAME + ".exe"
DATA = NAME + "_Data"
APP_ID = "282560"
STORE = STEAM / "steamapps"
GAME = STORE / "common" / NAME
ORIGINAL = Path.home() / "Library/Application Support/Steam/steamapps/common" / NAME
PROFILE = DRIVE / "users/Sikarugir/AppData/LocalLow/Nvizzio Creations/Rollercoaster Tycoon World"
BACKUPS = LOCAL / "backups"
DIAGNOSTICS = ROOT / "patches/bin/Release/net35/Rctw.Diagnostics.dll"
ASSETS = {
    "engine.tar.xz": (
        "https://github.com/Sikarugir-App/Engines/releases/download/v1.0/WS12WineSikarugir10.0_6.tar.xz",
        "9da7ee0cbf386522f3a9906943726d9c3c125dbbd9ab120e3cde80e88d6091b2",
    ),
    "template.tar.xz": (
        "https://github.com/Sikarugir-App/Wrapper/releases/download/v1.0/Template-1.0.11.tar.xz",
        "9fa15479e7ff6abd99c1d07be285fb95f41fc6991586502427152b1f7d6ccb8a",
    ),
    "bepinex.zip": (
        "https://github.com/BepInEx/BepInEx/releases/download/v5.4.23.6/BepInEx_win_x64_5.4.23.6.zip",
        "6c57a714a892efb4e9e1fef63d608a3391f30ec984031c465404e4ee381a0755",
    ),
}
STEAM_SETUP = "https://cdn.akamai.steamstatic.com/client/installer/SteamSetup.exe"
KNOWN_BUILD = {
    EXE: "d5b67a8d6a086ce9b52f99a640ba95a09fb64b8bc42e2e551b5479abe221d5b0",
    f"{DATA}/Managed/Assembly-CSharp.dll": "e9b62e75e86e91c672ba1fb00b5ba6293ac0c8241de31e51ad69c41f10342d02",
    f"{DATA}/Managed/mscorlib.dll": "f1b87d0fdd592b54f31527651afdb9316dcefb25b83600715fbaf78146e201f6",
}
DLL_OVERRIDE = rf"HKCU\Software\Wine\AppDefaults\{EXE}\DllOverrides"


def sha256(path):
    with path.open("rb") as stream:
        digest = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def download(name, url, expected=None):
    cache = LOCAL / "downloads"
    cache.mkdir(parents=True, exist_ok=True)
    path = cache / name
    if path.is_file() and (expected is None or sha256(path) == expected):
        return path
    with tempfile.TemporaryDirectory(dir=cache) as folder:
        part = Path(folder) / name
        subprocess.run(["/usr/bin/curl", "-fLSs", "--retry", "2", url, "-o", part], check=True)
        if expected is not None and sha256(part) != expected:
            raise RuntimeError(f"SHA-256 mismatch for {name}")
        part.replace(path)
    return path


def asset(name):
    return download(name, *ASSETS[name])


def wrapper_config(renderer="d3dmetal", flags="", trace=False, sync="msync"):
    path = CONTENTS / "Info.plist"
    settings = plistlib.loads(path.read_bytes())
    settings.update({
        "Skip Gecko": 1,
        "Skip Mono": 1,
        "D3DMETAL": int(renderer == "d3dmetal"),
        "DXMT": int(renderer == "dxmt"),
        "DXVK": 0,
        "WINEMSYNC": int(sync == "msync"),
        "WINEESYNC": 0,
        "Program Name and Path": "/Program Files (x86)/Steam/Steam.exe",
        "Program Flags": flags,
        "WINEDEBUG": "+timestamp,+pid,+tid,+seh,+loaddll" if trace else "-all,err+all",
    })
    path.write_bytes(plistlib.dumps(settings))


def wine_env(prefix=None):
    env = os.environ.copy()
    env.update({
        "WINEPREFIX": str(prefix or PREFIX),
        "DYLD_FALLBACK_LIBRARY_PATH": str(CONTENTS / "Frameworks"),
        "WINEDEBUG": "-all",
    })
    return env


def wine(*args, prefix=None):
    subprocess.run([SUPPORT / "wine/bin/wine", *args], env=wine_env(prefix), check=True)


def wait_for_wine(prefix=None):
    subprocess.run([SUPPORT / "wine/bin/wineserver", "-w"],
                   env=wine_env(prefix), check=True, timeout=30)


def create_prefix(prefix=None, log=None):
    env = wine_env(prefix)
    env["WINEDLLOVERRIDES"] = "mscoree,mshtml="
    with (log or LOCAL / "wineboot.log").open("wb") as output:
        subprocess.run([SUPPORT / "wine/bin/wine", "wineboot", "-u"], env=env,
                       stdout=output, stderr=subprocess.STDOUT, check=True, timeout=90)


def require_idle():
    processes = subprocess.check_output(["/bin/ps", "-axo", "comm="], text=True).splitlines()
    if any(process == str(LAUNCH) or
           (process.startswith(str(SUPPORT / "wine") + "/") and process.endswith("/wineserver"))
           for process in processes):
        raise RuntimeError("Close Windows Steam and the Wine wrapper before changing this environment.")


def prepare(source):
    if sys.platform != "darwin" or os.uname().machine != "arm64":
        raise RuntimeError("The runtime setup requires Apple silicon macOS.")
    subprocess.run(["/usr/bin/arch", "-x86_64", "/usr/bin/true"], check=True)
    RUNTIME.mkdir(parents=True, exist_ok=True)
    if not LAUNCH.is_file():
        template, engine = asset("template.tar.xz"), asset("engine.tar.xz")
        with tempfile.TemporaryDirectory(dir=RUNTIME) as folder:
            subprocess.run(["/usr/bin/tar", "-xf", template, "-C", folder], check=True)
            bundle = Path(folder) / "Template-1.0.11.app"
            support = bundle / "Contents/SharedSupport"
            subprocess.run(["/usr/bin/tar", "-xf", engine, "-C", support], check=True)
            (support / "wswine.bundle").rename(support / "wine")
            bundle.rename(WRAPPER)
    require_idle()
    wrapper_config()
    if not (PREFIX / "system.reg").is_file():
        create_prefix()
    if not (STEAM / "Steam.exe").is_file():
        installer = download("SteamSetup.exe", STEAM_SETUP)
        wine(installer, "/S")
        wait_for_wine()
        if not (STEAM / "Steam.exe").is_file():
            raise RuntimeError("Steam installer finished but Steam.exe is missing.")
    if source is not None and not GAME.exists():
        if not (source / EXE).is_file() or not (source / DATA).is_dir():
            raise RuntimeError(f"Game files are missing at {source}")
        GAME.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=GAME.parent) as folder:
            target = Path(folder) / NAME
            subprocess.run(["/bin/cp", "-cR", source, target], check=True)
            target.rename(GAME)
    print(f"Windows Steam library: {STORE}")
    print("Run the launcher in steam mode to sign in and verify the game through Steam.")


def configure_bepinex_entrypoint(game):
    path = game / "BepInEx/config/BepInEx.cfg"
    path.parent.mkdir(parents=True, exist_ok=True)
    text = path.read_text() if path.exists() else ""
    section = "[Preloader.Entrypoint]"
    if section not in text:
        text = text.rstrip() + f"\n\n{section}\nAssembly = UnityEngine.dll\n"
        text += "Type = SceneManager\nMethod = Internal_SceneLoaded\n"
    else:
        before, entrypoint = text.split(section, 1)
        settings, separator, after = entrypoint.partition("\n[")
        if all(setting in settings.splitlines() for setting in
               ("Assembly = UnityEngine.dll", "Type = Application", "Method = .cctor")):
            settings = settings.replace("\nType = Application\n", "\nType = SceneManager\n")
            settings = settings.replace("\nMethod = .cctor", "\nMethod = Internal_SceneLoaded")
            text = before + section + settings + separator + after
        else:
            return
    path.write_text(text.lstrip("\n"))


def community(enabled, game=None, prefix=None, plugin=None):
    game = game or GAME
    plugin = plugin or DIAGNOSTICS
    proxy = game / "winhttp.dll"
    inactive = game / "winhttp.dll.rctw-disabled"
    owner = game / ".rctw-doorstop"
    config = game / "doorstop_config.ini"
    if not owner.is_file() and any(path.exists() for path in (proxy, inactive, game / "BepInEx", config)):
        raise RuntimeError("This game copy has an existing loader that the launcher does not manage.")
    if enabled:
        for name, expected in KNOWN_BUILD.items():
            if sha256(game / name) != expected:
                raise RuntimeError(f"Community mode does not recognize {name}.")
        if not owner.is_file():
            with tempfile.TemporaryDirectory(dir=game) as folder:
                staging = Path(folder)
                with ZipFile(asset("bepinex.zip")) as package:
                    for name in package.namelist():
                        if name.startswith("BepInEx/core/") or name == "doorstop_config.ini":
                            package.extract(name, staging)
                    (staging / inactive.name).write_bytes(package.read(proxy.name))
                installed = []
                try:
                    for path in (staging / "BepInEx", staging / config.name, staging / inactive.name):
                        destination = game / path.name
                        path.rename(destination)
                        installed.append((destination, path))
                    owner.touch()
                except OSError:
                    for destination, path in reversed(installed):
                        destination.rename(path)
                    raise
        if not (proxy.is_file() or inactive.is_file()) or not (game / "BepInEx/core/BepInEx.Preloader.dll").is_file():
            raise RuntimeError(f"Incomplete BepInEx installation in {game}")
        configure_bepinex_entrypoint(game)
        if plugin.is_file():
            plugins = game / "BepInEx/plugins"
            plugins.mkdir(parents=True, exist_ok=True)
            shutil.copy2(plugin, plugins / plugin.name)
        wine("reg", "add", DLL_OVERRIDE, "/v", "winhttp", "/d", "native,builtin", "/f", prefix=prefix)
        wait_for_wine(prefix)
        if inactive.is_file():
            inactive.replace(proxy)
    elif owner.is_file() and proxy.is_file():
        proxy.replace(inactive)


def stamp():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")


def game_profiles():
    profiles = set()
    for user in (DRIVE / "users").glob("*"):
        company = user / "AppData/LocalLow/Nvizzio Creations"
        profiles.update(path.resolve() for path in company.glob("*")
                        if path.is_dir() and path.name.casefold() == NAME.casefold())
    return sorted(profiles) or [PROFILE]


def save_inventory(source):
    paths = {}
    for base, dirs, files in os.walk(source, followlinks=False):
        directory = Path(base)
        dirs[:] = [name for name in dirs if not (directory / name).is_symlink()]
        if directory == source:
            dirs[:] = [name for name in dirs if name.casefold() != "autosavetemp"]
        for name in files:
            path = directory / name
            if not path.is_symlink() and path.is_file():
                stat = path.stat()
                paths[path.relative_to(source).as_posix()] = (stat.st_size, stat.st_mtime_ns, stat.st_ino)
    return paths


def backup(source=PROFILE / "Saves", destination=BACKUPS):
    inventory = save_inventory(source)
    if not inventory:
        return None
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / f"{stamp()}.zip"
    with tempfile.TemporaryDirectory(dir=destination) as folder:
        archive_path = Path(folder) / "backup.zip"
        with ZipFile(archive_path, "w", ZIP_DEFLATED) as archive:
            for relative in sorted(inventory):
                archive.write(source / relative, f"Saves/{relative}")
        if inventory != save_inventory(source):
            raise RuntimeError("Saves changed during backup. Retrying after the game closes is recommended.")
        with ZipFile(archive_path) as archive:
            if archive.testzip() is not None:
                raise RuntimeError("Backup archive did not pass its CRC check.")
        archive_path.replace(target)
    print(f"Save backup: {target}", flush=True)
    return target


def backup_profiles():
    return [path for profile in game_profiles() if (path := backup(profile / "Saves")) is not None]


def collect(run):
    started = (run / "run.json").stat().st_mtime
    candidates = {
        "unity-game-directory.log": GAME / "output_log.txt",
        "unity-data-directory.log": GAME / DATA / "output_log.txt",
        "unity-session.log": DRIVE / "rctw-logs" / f"{run.name}.log",
        "bepinex.log": GAME / "BepInEx/LogOutput.log",
        "managed-exceptions.log": GAME / "BepInEx/RctwExceptions.log",
        "wrapper-LastRunWine.log": CONTENTS / "Logs/LastRunWine.log",
        "steam-transport.txt": STEAM / "logs/transport_client.txt",
        "steam-transport-ui.txt": STEAM / "logs/transport_steamui.txt",
        "steam-console.txt": STEAM / "logs/console_log.txt",
        "steam-gameprocess.txt": STEAM / "logs/gameprocess_log.txt",
        "steam-content.txt": STEAM / "logs/content_log.txt",
    }
    for index, profile in enumerate(game_profiles()):
        candidates[f"unity-output_log-{index}.txt"] = profile / "output_log.txt"
        for path in (profile / "Logs").glob("*.log"):
            candidates[f"game-{index}-{path.name}"] = path
    user_dirs = {(user / "AppData/Local/Temp").resolve() for user in (DRIVE / "users").glob("*")}
    for index, root in enumerate([GAME, GAME / DATA, *game_profiles(), *sorted(user_dirs), STEAM / "dumps"]):
        for pattern in ("*/crash.dmp", "*/error.log", "crash.dmp", "error.log", "*.mdmp"):
            for path in root.glob(pattern):
                candidates[f"crash-{index}-{path.parent.name}-{path.name}"] = path
    for root in (Path.home() / "Library/Logs/DiagnosticReports", Path("/Library/Logs/DiagnosticReports")):
        for path in root.glob("*.ips"):
            filename = path.name.casefold()
            if any(part in filename for part in ("wine", "sikarugir", "rollercoaster", "steam")):
                candidates[f"macos-{path.name}"] = path
    for name, path in candidates.items():
        if path.is_file() and path.stat().st_mtime >= started:
            shutil.copy2(path, run / name)


def launch(mode, renderer, trace, force_d3d11, sync):
    if not (STEAM / "Steam.exe").is_file():
        raise RuntimeError("Run prepare first.")
    require_idle()
    if mode != "steam":
        if not (STORE / f"appmanifest_{APP_ID}.acf").is_file():
            raise RuntimeError("Run steam mode and click Install to verify the staged game files.")
        backup_profiles()
        community(mode == "community")
    elif (GAME / ".rctw-doorstop").is_file():
        community(False)
    run = LOCAL / "logs" / stamp()
    run.mkdir(parents=True)
    flags = ""
    if mode != "steam":
        (DRIVE / "rctw-logs").mkdir(exist_ok=True)
        flags = f"-applaunch {APP_ID} -logFile C:/rctw-logs/{run.name}.log"
        if force_d3d11:
            flags += " -force-d3d11"
    wrapper_config(renderer, flags, trace, sync)
    (run / "run.json").write_text(json.dumps({
        "mode": mode, "renderer": renderer, "sync": sync, "trace": trace, "launch_flags": flags,
        "macOS": subprocess.check_output(["/usr/bin/sw_vers", "-productVersion"], text=True).strip(),
        "engine": (SUPPORT / "wine/version").read_text().strip(),
        "game": {name: sha256(GAME / name) for name in KNOWN_BUILD if (GAME / name).is_file()},
    }, indent=2) + "\n")
    print(f"Session logs: {run}", flush=True)
    try:
        with (run / "wrapper.log").open("wb") as output:
            result = subprocess.run([LAUNCH, "debug"], stdout=output, stderr=subprocess.STDOUT)
        (run / "exit-status").write_text(f"{result.returncode}\n")
        result.check_returncode()
    finally:
        collect(run)
        if mode != "steam":
            backup_profiles()


def profile(run, pid, seconds):
    command = subprocess.check_output(["/bin/ps", "-p", str(pid), "-o", "comm="], text=True).strip()
    if not command.endswith("\\" + EXE):
        raise RuntimeError(f"PID {pid} is not the RCTW Windows process.")
    if not (run / "run.json").is_file():
        raise RuntimeError(f"Expected a launcher session directory: {run}")
    prefix = f"profile-{stamp()}"
    with (run / f"{prefix}-sample-status.log").open("wb") as report:
        sampler = subprocess.Popen(["/usr/bin/sample", str(pid), str(seconds), "10",
                                    "-file", str(run / f"{prefix}-sample.log")],
                                   stdout=report, stderr=subprocess.STDOUT)
        try:
            with (run / f"{prefix}-metrics.tsv").open("w") as metrics:
                metrics.write("timestamp_utc\tcpu_percent\trss_kib\n")
                for _ in range(seconds):
                    result = subprocess.run(["/bin/ps", "-p", str(pid), "-o", "%cpu=", "-o", "rss="],
                                            capture_output=True, text=True)
                    if result.returncode:
                        break
                    cpu, rss = result.stdout.split()
                    metrics.write(f"{stamp()}\t{cpu}\t{rss}\n")
                    metrics.flush()
                    time.sleep(1)
        finally:
            sampler.wait()
    if sampler.returncode:
        raise RuntimeError(f"macOS sample did not complete. See {run / (prefix + '-sample-status.log')}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    setup = commands.add_parser("prepare")
    setup.add_argument("--source", type=Path, default=ORIGINAL)
    setup.add_argument("--no-copy", action="store_true")
    play = commands.add_parser("launch")
    play.add_argument("mode", choices=("steam", "vanilla", "community"), nargs="?", default="vanilla")
    play.add_argument("--renderer", choices=("d3dmetal", "dxmt", "wined3d"), default="d3dmetal")
    play.add_argument("--trace", action="store_true")
    play.add_argument("--force-d3d11", action="store_true")
    play.add_argument("--sync", choices=("msync", "server"), default="msync")
    commands.add_parser("backup")
    gather = commands.add_parser("collect")
    gather.add_argument("run", type=Path)
    measure = commands.add_parser("profile")
    measure.add_argument("run", type=Path)
    measure.add_argument("pid", type=int)
    measure.add_argument("--seconds", type=int, choices=range(1, 61), metavar="1-60", default=20)
    args = parser.parse_args()
    LOCAL.mkdir(exist_ok=True)
    if args.command == "collect":
        collect(args.run)
        return
    if args.command == "profile":
        profile(args.run, args.pid, args.seconds)
        return
    with (LOCAL / "launcher.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise RuntimeError("Another launcher command is still active.") from error
        if args.command == "prepare":
            prepare(None if args.no_copy else args.source.expanduser().resolve())
        elif args.command == "launch":
            launch(args.mode, args.renderer, args.trace, args.force_d3d11, args.sync)
        else:
            require_idle()
            if not backup_profiles():
                print("No committed saves found in the Wine profile.")


if __name__ == "__main__":
    try:
        main()
    except (RuntimeError, OSError, subprocess.SubprocessError) as error:
        sys.exit(str(error))
