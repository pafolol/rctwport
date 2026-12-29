using System;
using System.Collections;
using System.Reflection;
using BepInEx.Logging;
using HarmonyLib;

namespace Rctw.Community
{
    internal static class PathContourPatch
    {
        private static MethodInfo getCustomOutlines;
        private static ManualLogSource log;

        public static void Install(Assembly game, ManualLogSource logger)
        {
            Type transition = game.GetType("Assets.Scripts.Paths.Hub.JointTransition", true);
            MethodInfo build = AccessTools.DeclaredMethod(transition, "BuildCurveContour");
            getCustomOutlines = AccessTools.DeclaredMethod(transition, "GetCustomOutlines");
            if (build == null || getCustomOutlines == null)
            {
                throw new MissingMethodException(transition.FullName, "BuildCurveContour / GetCustomOutlines");
            }

            log = logger;
            var harmony = new Harmony("rctw.community.path-contours");
            harmony.Patch(build, prefix: new HarmonyMethod(
                AccessTools.DeclaredMethod(typeof(PathContourPatch), "CheckCustomOutlines")));
        }

        private static void CheckCustomOutlines(ref bool __4, object __5)
        {
            if (!__4)
            {
                return;
            }

            // The game checks endpoint positions first, then classifies custom outlines by
            // distance to the connection center. Only the second test provides usable outlines.
            object[] arguments = { __5, null };
            getCustomOutlines.Invoke(null, arguments);
            if (((ICollection)arguments[1]).Count == 0)
            {
                __4 = false;
                log.LogInfo("Path junction contour fallback: game classified zero custom outlines.");
            }
        }
    }
}
