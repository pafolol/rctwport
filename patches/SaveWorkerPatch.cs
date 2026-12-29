using System;
using System.Reflection;
using HarmonyLib;

namespace Rctw.Community
{
    internal static class SaveWorkerPatch
    {
        private const string ThreadingNamespace = "Assets.Scripts.App.Threading.";
        private const string PatchId = "rctw.community.save-workers";
        private static readonly WorkerFailures Failures = new WorkerFailures();
        private static Type[] saveWorkerTypes;

        public static void Install(Assembly assembly)
        {
            Type threadJob = assembly.GetType(ThreadingNamespace + "ThreadedJob", true);
            saveWorkerTypes = new[]
            {
                assembly.GetType(ThreadingNamespace + "DataObjectSyncJob", true),
                assembly.GetType(ThreadingNamespace + "StoryDataObjectSyncJob", true),
                assembly.GetType(ThreadingNamespace + "TerrainSyncJob", true),
                assembly.GetType(ThreadingNamespace + "ParkDataSyncJob", true)
            };
            MethodInfo start = RequireMethod(threadJob, "Start");
            MethodInfo update = RequireMethod(threadJob, "Update");
            MethodInfo run = RequireMethod(threadJob, "Run");

            Harmony harmony = new Harmony(PatchId);
            try
            {
                harmony.Patch(start, prefix: Callback("BeforeStart"));
                harmony.Patch(update, prefix: Callback("BeforeUpdate"));
                harmony.Patch(run, finalizer: Callback("OnWorkerExit"));
            }
            catch
            {
                harmony.Unpatch(run, HarmonyPatchType.Finalizer, PatchId);
                harmony.Unpatch(update, HarmonyPatchType.Prefix, PatchId);
                harmony.Unpatch(start, HarmonyPatchType.Prefix, PatchId);
                throw;
            }
        }

        private static MethodInfo RequireMethod(Type type, string name, Type[] parameters = null)
        {
            MethodInfo method = AccessTools.DeclaredMethod(type, name, parameters);
            if (method == null)
            {
                throw new MissingMethodException(type.FullName, name);
            }
            return method;
        }

        private static HarmonyMethod Callback(string name)
        {
            return new HarmonyMethod(RequireMethod(typeof(SaveWorkerPatch), name));
        }

        private static void BeforeStart(object __instance)
        {
            if (IsSaveWorker(__instance))
            {
                Failures.Clear(__instance);
            }
        }

        private static void BeforeUpdate(object __instance)
        {
            if (IsSaveWorker(__instance))
            {
                Failures.Rethrow(__instance);
            }
        }

        private static Exception OnWorkerExit(object __instance, Exception __exception)
        {
            if (__exception == null || __exception is System.Threading.ThreadAbortException ||
                !IsSaveWorker(__instance))
            {
                return __exception;
            }

            // Deliver the original failure to the coroutine before Update can call OnFinished.
            Failures.Record(__instance, __exception);
            return null;
        }

        private static bool IsSaveWorker(object job)
        {
            return Array.IndexOf(saveWorkerTypes, job.GetType()) >= 0;
        }
    }
}
