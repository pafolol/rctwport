using System;
using System.Reflection;
using BepInEx.Logging;
using HarmonyLib;

namespace Rctw.Community
{
    internal static class ParkLoadTrace
    {
        private static ManualLogSource log;

        public static void Install(Assembly gameAssembly, ManualLogSource logger)
        {
            Type tracker = gameAssembly.GetType("Assets.Scripts.App.LoadingTimeTracker", true);
            MethodInfo begin = AccessTools.DeclaredMethod(tracker, "BeginSample", new[] { typeof(string) });
            if (begin == null)
            {
                throw new MissingMethodException(tracker.FullName, "BeginSample");
            }

            log = logger;
            var harmony = new Harmony("rctw.community.park-load-trace");
            harmony.Patch(begin, prefix: new HarmonyMethod(AccessTools.DeclaredMethod(typeof(ParkLoadTrace), "Trace")));
        }

        private static void Trace(string __0)
        {
            if (__0 != null && __0.StartsWith("Game.", StringComparison.Ordinal))
            {
                log.LogInfo("Park load stage: " + __0);
            }
        }
    }
}
