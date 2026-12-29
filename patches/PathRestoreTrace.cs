using System;
using System.Reflection;
using BepInEx.Logging;
using HarmonyLib;

namespace Rctw.Community
{
    internal static class PathRestoreTrace
    {
        [ThreadStatic]
        private static bool restoring;
        [ThreadStatic]
        private static int restoreOperation;
        private static ManualLogSource log;

        public static void Install(Assembly game, ManualLogSource logger)
        {
            log = logger;
            var harmony = new Harmony("rctw.community.path-restore-trace");
            harmony.Patch(Require(game, "PathManager", "Restore"), prefix: Hook("StartRestore"),
                finalizer: Hook("EndRestore"));

            Trace(harmony, game, "PathManager", "CreatePathCurve", "CreateHub");
            Trace(harmony, game, "PathHubEntityBuilder", "PostLoad", "Rebuild");
            Trace(harmony, game, "PathHubCurvesBuilder", "RebuildIfNeeded", "OffsetConnections",
                "RebuildContours", "AddContourSpline", "RebuildTransitions");
            Trace(harmony, game, "PathHubMeshBuilder", "RebuildMeshes", "AddCurveContour");
            Trace(harmony, game, "Assets.Scripts.Paths.Hub.JointTracer", "FindTransitionOffset");
            Trace(harmony, game, "Assets.Scripts.Paths.Hub.JointTransition", "BuildContour",
                "BuildCurveContour", "BuildCapContour", "BuildSplineCurve", "CreateControur",
                "IsCapContour", "GetCustomOutlines", "GetMainOutlines", "GetHubRect", "GetOutlineRay");
            Trace(harmony, game, "Assets.Scripts.Paths.Hub.ConnectionOutline", "IsOutlineOf");
            Trace(harmony, game, "Assets.Scripts.Paths.Hub.ContourLine", "ExtractGripPoint");
            Trace(harmony, game, "Assets.Scripts.Paths.Hub.PathHubRect", "Intersect");
            Trace(harmony, game, "PathCurve", "RebuildCurve2d", "RebuildCurve3d");
        }

        private static void Trace(Harmony harmony, Assembly game, string type, params string[] methods)
        {
            Type target = game.GetType(type, true);
            foreach (string name in methods)
            {
                bool found = false;
                foreach (MethodInfo method in AccessTools.GetDeclaredMethods(target))
                {
                    if (method.Name == name)
                    {
                        harmony.Patch(method, prefix: Hook("Before"), postfix: Hook("After"));
                        found = true;
                    }
                }
                if (!found)
                {
                    throw new MissingMethodException(type, name);
                }
            }
        }

        private static MethodInfo Require(Assembly game, string type, string method)
        {
            return AccessTools.DeclaredMethod(game.GetType(type, true), method)
                ?? throw new MissingMethodException(type, method);
        }

        private static HarmonyMethod Hook(string name)
        {
            return new HarmonyMethod(AccessTools.DeclaredMethod(typeof(PathRestoreTrace), name));
        }

        private static void StartRestore()
        {
            restoreOperation = 0;
            restoring = true;
        }

        private static void EndRestore(Exception __exception)
        {
            restoring = false;
            if (__exception != null)
            {
                log.LogError(__exception);
            }
        }

        private static void Before(MethodBase __originalMethod, out int __state)
        {
            __state = 0;
            if (restoring)
            {
                __state = ++restoreOperation;
                log.LogInfo("Path restore " + __state + " enter "
                    + __originalMethod.DeclaringType.Name + "." + __originalMethod.Name);
            }
        }

        private static void After(int __state)
        {
            if (__state != 0)
            {
                log.LogInfo("Path restore " + __state + " exit");
            }
        }
    }
}
