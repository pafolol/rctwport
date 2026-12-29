# Issue ledger

## SAVE-001. A failed save worker leaves the autosave waiter pending

- **Classification** Original managed code. The failure occurs in the shipped assembly on the host .NET test runtime as well as being visible in the original IL control flow.
- **Reproduction** `tests/ManagedRegression` executes the shipped `ThreadedJob.Run` against a test worker that throws an I/O exception. `IsDone` remains false and the original `WaitFor` keeps yielding. A successful worker completes normally.
- **Root cause** `Run` only sets completion after `ThreadFunction` returns. A thrown worker error has no handoff to the waiting coroutine.
- **Implemented change** The opt-in Harmony patch records the original exception for the four save worker types. The waiting side throws it as the inner exception before `OnFinished` can run. A failed worker retains its failed state and cannot take the success path. Other workers keep their original behavior.
- **Verification** The host regression reproduces the original failure and checks failure identity, successful worker isolation, and reset. The Unity 5.4.3p1 batch-mode regression starts two real `TerrainSyncJob` threads and injects an I/O exception into one. The successful worker completes and the failed worker delivers the exact exception to its main-thread waiter. Full park autosave remains a release gate.

## COMPAT-001. Sikarugir's prefix creation command can wait indefinitely

- **Classification** Compatibility setup, outside the game.
- **Reproduction** A second test wrapper ran `WSS-wineprefixcreate` while the main Windows Steam wrapper was open. Its registry had been written, but the command stayed in `waitUntilAllProcessesEnd` according to a native sample.
- **Implemented change** The launcher calls the bundled Wine's `wineboot` directly with the isolated prefix and installs Steam silently. It waits for that specific prefix to settle after setup.
- **Verification** A fresh launcher workspace installed Windows Steam and staged the game, then a repeat of the same setup completed while the main wrapper remained open.

## STEAM-001. DLC refresh throws during direct unsigned-in launch

- **Classification** Original managed call path observed with unavailable Steam. Authorized Steam playback and a Windows control are pending.
- **Reproduction** Start the unmodified game directly from its isolated copy without an initialized Steam client. The Unity log records `Steamworks is not initialized` from `SteamLinkController.UpdateDlcStatus`.
- **Root cause observed** DLC refresh reaches `SteamApps.BIsDlcInstalled` before the client is available. The code does not reset its pending refresh flag when that call throws.
- **Disposition** The normal launcher starts via Windows Steam. The authenticated D3DMetal startup reached the menu without that exception.

## COMPAT-002. MSync exhausts its node pool during the sandbox hang

- **Classification** Wine synchronization warning. The park also stalls with MSync disabled.
- **Reproduction** Attempt to restore the affected sandbox save on Wine Sikarugir 10.0 revision 6 with MSync active. The wrapper log records repeated `msync: warn: node memory pool exhausted` messages while the game remains on the load screen.
- **Implemented change** The launcher accepts `--sync server` to disable MSync and ESync for a fresh session.
- **Verification** The same save reached the same trailing path-intersection messages with server synchronization and no MSync warnings. This isolates the warning flood from the underlying restore hang. [MSync implementation notes](https://github.com/gauthierpiarrette/highball-engine/blob/main/patches/README.md)

## COMPAT-003. The default BepInEx hook can run before Unity finishes loading assemblies

- **Classification** Mod loader compatibility on the tested Unity 5.4.3p1 and Wine configuration.
- **Reproduction** Load diagnostics with the default `Application..cctor` preloader hook. Game assembly reflection from the plugin's `Awake` produced serialization errors. Moving the work to `Start` exposed a native `GameObject.Internal_AddComponentWithType` access violation while the early chainloader attached the plugin.
- **Implemented change** Use `SceneManager.Internal_SceneLoaded` as the preloader hook for this build and resolve the game assembly from the loaded assemblies after startup.
- **Verification** The authenticated graphical session reached the menu and enabled park-load tracing. The disposable in-engine save-worker regression also passed with the later hook.

## LOAD-001. A sandbox autosave stalls during park reconstruction

- **Classification** Original game restore defect. The player reproduced the progress-dependent failure on multiple Windows PCs.
- **Reproduction** Open the affected sandbox autosave. In the authenticated graphical repro, the process stays alive on “Building your park” with either Wine synchronization setting.
- **Root cause** The authenticated replay reaches the 83rd junction in restore order. `JointTransition.BuildCurveContour` treats the endpoint-based custom-junction result as a guarantee that the distance-based `GetCustomOutlines` returns at least one outline. Both grip-point calculations and `GetHubRect` return. The next `custom[0]` access throws `ArgumentOutOfRangeException` before `PathHubRect.Intersect` can run.
- **Implemented change** The optional `FixEmptyCustomJunctions` Harmony prefix asks the game's existing classifier whether it found any custom outlines. For an empty result it selects the game's ordinary contour branch.
- **Verification** The failing save set matched the verified backup byte for byte before replay. The unpatched authenticated run logged the exception. The patched authenticated run used the regular fallback three times, finished paths, coasters, and the remaining restore stages, and displayed the playable sandbox park. The logs and screenshot are in the local test session.

## TEST-001. A separate fault-injection plugin crashed during component creation

- **Classification** Regression fixture crash under Wine and Unity 5.4.3p1. The scope on Windows is unknown.
- **Reproduction** Load the original two-plugin fixture in batch mode. Unity reports native access violation `0xc0000005`, reading address `0x28` in the player during `GameObject.Internal_AddComponentWithType` from BepInEx Chainloader. Both runs produced a Unity error report and minidump.
- **Implemented change** The regression uses a dedicated build of the existing diagnostics component. The fixture is compiled out of the release build. The root cause within Unity's component creation is unconfirmed.
- **Verification** The one-component regression passed on the same runtime. Crash reports are retained in local test logs.

## Follow-up candidates

- Header and water save helpers return false on failure and both autosave coroutines discard those returns. Inject and reproduce each failure before changing the game.
- Component promotion deletes existing destination files before moving each replacement. Reproduce an interruption during promotion in a disposable profile and check which prior components survive. Launcher backups provide a recovery copy at session boundaries.
