using System;
using System.Collections;
using Assets.Scripts.Backend.Game.SaveLoad;
using Assets.Scripts.Backend.Game.SaveLoad.Data;
using BepInEx.Logging;
using CarbonCore.Unity.Utils.Logic;
using MenuDefinitions;

internal static class ParkLoadReproduction
{
    public static IEnumerator Run(ManualLogSource log)
    {
        string target = Environment.GetEnvironmentVariable("RCTW_REPRO_SAVE");
        if (string.IsNullOrEmpty(target))
        {
            throw new InvalidOperationException("Set RCTW_REPRO_SAVE to the copied save basename.");
        }
        DateTime deadline = DateTime.UtcNow.AddSeconds(60);
        while (MainMenuLegacy.Instance == null && DateTime.UtcNow < deadline)
        {
            yield return null;
        }
        if (MainMenuLegacy.Instance == null)
        {
            throw new InvalidOperationException("The original main menu did not initialize.");
        }
        yield return null;

        SaveSystem system = UnitySingleton<SaveSystem>.Instance;
        system.RefreshSavedGames();
        foreach (SaveGame save in system.GetSaveGames(null, false))
        {
            if (string.Equals(save.Name, target, StringComparison.Ordinal))
            {
                log.LogInfo("Replaying copied park save " + save.Name);
                MainMenuLegacy.Instance.LoadGame(new LoadGameItem(save));
                yield break;
            }
        }
        throw new InvalidOperationException("The game did not discover the copied save " + target);
    }
}
