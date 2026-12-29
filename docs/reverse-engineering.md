# Reverse engineering notes

## Build and tool evidence

- Steam build `3101935`, Unity `5.4.3p1` revision `00292ff31167`, Windows x86-64 player. `Assembly-CSharp.dll` has CLI metadata `v2.0.50727` and references `mscorlib` 2.0.0.0. The loaded CLR reported `2.0.50727.1433`. Build IDs and hashes are in the launcher.
- `tools/analyze.sh` uses REA `6.10.1`, the same version as the local checkout, for managed metadata, signatures, CIL anchors, and P/Invoke inventory. It uses ILSpyCmd `11.0.0.9375` for focused decompilation. The REA native-boundary scan needs the larger metadata allowance. Output stays in `.local/analysis/`. [REA](https://github.com/morluto/rea) · [ILSpyCmd](https://github.com/icsharpcode/ILSpy/tree/master/ICSharpCode.ILSpyCmd)
- The BepInEx release, bundled HarmonyX and Mono.Cecil 0.10.4, and diagnostics build all reference the 2.0 core library. The Windows x64 Doorstop proxy was observed loading as native under Wine. BepInEx's Cecil-backed preloader patched `UnityEngine` in memory, the chainloader loaded the diagnostics plugin, and HarmonyX detoured a diagnostic method. This supports runtime patches first and Cecil preloader patches if an early change is needed. [BepInEx release](https://github.com/BepInEx/BepInEx/releases/tag/v5.4.23.6) · [HarmonyX](https://github.com/BepInEx/HarmonyX) · [Mono.Cecil](https://github.com/jbevain/cecil)
- REA recovered P/Invoke module references including `AkSoundEngine`, `CSteamworks`, `sdkencryptedappticket`, `kernel32`, and `user32.dll`. PE imports show Wwise uses `MSVCR100.dll`. Load and sound output should be checked independently.

## Gameplay entry points

| System | Exact type or method | Finding |
| --- | --- | --- |
| Save and load | `Assets.Scripts.App.GameSaveLoad` | Coordinates serialization and mode-specific state. The save header, terrain/water, and park data have separate commit functions. |
| Autosave | `Assets.Scripts.App.Autosave.ExecuteSandboxSave` and `ExecuteStorySave` | Wait on data snapshot, terrain, and park-data workers. After the waits, the staged save is moved from `AutosaveTemp` to `Saves`. |
| Save component moves | `Assets.Scripts.Backend.Game.SaveLoad.SaveBase<T>.ChangeRoot` | Moves existing files one at a time and deletes a destination component before replacing it. |
| Worker completion | `Assets.Scripts.App.Threading.ThreadedJob.Run`, `Update`, `WaitFor` | A worker returns to `Run`, which marks it done. `Update` calls `OnFinished` on the waiting side. |
| Simulation | `Assets.Scripts.App.GameRuntime`, `Assets.Scripts.AI.AISystem` | Starting points for a representative park's simulation workload. |
| Guest routing | `Assets.Scripts.Backend.AI.Logic.Pathfinding.PathFinding.Navigate` | Validates and prepares a request, then dispatches address, teleport, random, and queue-exit routes. Sample before changing algorithms or allocation behavior. |
| Rides and finances | `Assets.Scripts.Coaster.System.CoasterManager`, `Assets.Scripts.Finance.FinanceManager` | Starting points for ride-state and finance regression scenarios. |
| Steam and DLC | `Assets.Scripts.Backend.Game.Logic.SteamLinkController` | Updates DLC state through SteamLink and Steamworks. Check changes against an authenticated launcher session. |

## Comparison runs

Use the same save copy, camera, simulation speed, and graphics settings for vanilla Wine, community Wine, and a Windows control when available. Measure idle menu, paused park, running park, and repeated load/close. CPU and RSS sampling works on the D3DMetal process. The short startup capture is insufficient evidence of a leak or simulation bottleneck.
