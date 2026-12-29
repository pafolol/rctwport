# RCTW Community Edition for Apple silicon

This project runs an owned Windows Steam copy of RollerCoaster Tycoon World with Wine and Rosetta. The launcher copies the original game into a project-local Windows Steam library. Community patches load through BepInEx and Harmony. The Steam source folder and shipped game assemblies remain untouched.

## Set up and play

Requirements are Apple silicon macOS, Rosetta, Python 3.9 or newer, and a Steam account that owns the game. The tested runtime is Sikarugir template `1.0.11` with Wine engine `WS12WineSikarugir10.0_6`. The launcher verifies SHA-256 hashes for the wrapper, engine, and optional BepInEx download. Steam updates its client independently.

```sh
python3 launcher.py prepare
python3 launcher.py launch steam
```

Use the Windows Steam window to sign in and click **Install** in the RCTW library entry. Keep the default library so Steam finds the staged files and verifies them. Once the button says **Play**, exit Windows Steam before starting the launcher again. A double-click on **Play RCTW.command** launches the vanilla baseline through Windows Steam.

```sh
./'Play RCTW.command' vanilla --renderer d3dmetal
./'Play RCTW.command' vanilla --renderer dxmt --trace --force-d3d11
```

Use `prepare --source /path/to/game` for a Steam library in a different location. The Wine wrapper, Steam copy, results, and backups live under `.local/`. D3DMetal is the default based on a verified device initialization in the unmodified player. DXMT also initialized Direct3D 11 on this Mac. WineD3D is available for comparison. [Sikarugir engines](https://github.com/Sikarugir-App/Engines) · [Sikarugir wrapper](https://github.com/Sikarugir-App/Wrapper) · [Apple Game Porting Toolkit](https://developer.apple.com/games/game-porting-toolkit/)

## Community mode

```sh
tools/analyze.sh
tools/build-patches.sh
./'Play RCTW.command' community --trace
```

Community mode checks the executable, game assembly, and Unity Mono core-library hashes for Steam build `3101935`. It installs Windows x64 BepInEx `5.4.23.6` with a per-game Wine override for Doorstop's `winhttp.dll`. The diagnostics plugin records Unity errors, assertions, and exception stack traces. Switching to vanilla disables the Doorstop proxy. Build and decompilation output stay local.

The optional `FixEmptyCustomJunctions`, `ParkLoadTrace`, `PathRestoreTrace`, `HarmonySmokeTest`, and `SaveWorkerFailureHandoff` switches are in `BepInEx/config/rctw.community.diagnostics.cfg` inside the copied game. Enable `FixEmptyCustomJunctions` under `[Gameplay]` for saves affected by LOAD-001. `ParkLoadTrace` records the original load and restore stages. Use `--sync server` to run without Wine's MSync and ESync optimizations. See the [issue ledger](docs/issues.md) for verification status and the [reverse engineering notes](docs/reverse-engineering.md) for targets.

## Saves and diagnostics

- Vanilla and community launches back up the Wine profile's `Saves` tree before launch and after the wrapper exits. Each ZIP is checked before publication under `.local/backups/`. It includes story saves and all components of each park. It skips `AutosaveTemp`, where the game stages incomplete writes. Run `python3 launcher.py backup` with Windows Steam closed for an on-demand backup. A CRC check verifies the archive contents. In-game load testing is a separate check.
- Each run writes `run.json`, the wrapper status, and available Unity, BepInEx, Steam transport, and crash files under `.local/logs/`. Run `python3 launcher.py collect <session-dir>` to gather updated evidence while Windows Steam is open or to collect a crash report published after exit. `--trace` enables Wine exception and DLL load tracing.
- Run `python3 launcher.py profile <session-dir> <game-pid> --seconds 20` to capture macOS stack samples and CPU/RSS measurements. Use the PID corresponding to the Windows game executable, not Steam or wineserver. Measure the same park and camera under the same render settings for comparisons.

```sh
python3 -m unittest discover -s tests
# Use the SDK provisioned by tools/analyze.sh.
.local/runtime/dotnet/dotnet run --project tests/ManagedRegression -p:GameManaged="/path/to/game_Data/Managed"
python3 tools/run-unity-regression.py
```

The Unity regression runner builds a separate diagnostic assembly and exercises real save workers in a disposable Wine prefix. Standard community launches use the release assembly. Authenticated Steam launch, park save/reload, audio, DLC, Workshop, and simulation benchmarks are release gates.
