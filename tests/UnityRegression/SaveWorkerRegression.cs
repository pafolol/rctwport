using System;
using System.Collections;
using System.IO;
using System.Reflection;
using System.Threading;
using Assets.Scripts.App.Threading;
using HarmonyLib;

internal static class SaveWorkerScenario
{
    private const string PatchId = "rctw.community.save-workers";
    private static readonly IOException Expected = new IOException("Injected disposable terrain write failure.");
    private static TerrainSyncJob failingJob;

    public static void Verify(Action reportSuccess)
    {
        MethodInfo run = AccessTools.DeclaredMethod(typeof(ThreadedJob), "Run");
        Patches patchInfo = Harmony.GetPatchInfo(run);
        if (patchInfo == null || !patchInfo.Owners.Contains(PatchId))
        {
            throw new InvalidOperationException("Enable SaveWorkerFailureHandoff for the regression fixture.");
        }

        var success = new TerrainSyncJob(null, null, false);
        failingJob = new TerrainSyncJob(null, null, false);
        MethodInfo worker = AccessTools.DeclaredMethod(typeof(TerrainSyncJob), "ThreadFunction");
        var injector = new Harmony("rctw.test.save-worker");
        MethodInfo fault = AccessTools.DeclaredMethod(typeof(SaveWorkerScenario), "InjectFailure");
        injector.Patch(worker, prefix: new HarmonyMethod(fault));
        try
        {
            int mainThread = Thread.CurrentThread.ManagedThreadId;
            success.Start();
            failingJob.Start();
            DateTime deadline = DateTime.UtcNow.AddSeconds(15);
            IEnumerator failedWaiter = failingJob.WaitFor();
            bool failureReceived = false;
            while ((!success.IsDone || !failureReceived) && DateTime.UtcNow < deadline)
            {
                if (!failureReceived)
                {
                    failureReceived = CheckForFailure(failedWaiter, mainThread);
                }
                Thread.Sleep(5);
            }

            if (!failureReceived || !success.IsDone || failingJob.IsDone || success.WaitFor().MoveNext())
            {
                throw new InvalidOperationException("A worker failed to complete correctly.");
            }
            reportSuccess();
        }
        finally
        {
            injector.Unpatch(worker, HarmonyPatchType.Prefix, injector.Id);
            failingJob = null;
        }
    }

    private static bool CheckForFailure(IEnumerator waiter, int mainThread)
    {
        try
        {
            if (!waiter.MoveNext())
            {
                throw new InvalidOperationException("Failed worker appeared to complete successfully.");
            }
            return false;
        }
        catch (InvalidOperationException error)
        {
            if (!ReferenceEquals(error.InnerException, Expected)
                || Thread.CurrentThread.ManagedThreadId != mainThread)
            {
                throw;
            }
            return true;
        }
    }

    private static void InjectFailure(TerrainSyncJob __instance)
    {
        if (ReferenceEquals(__instance, failingJob))
        {
            throw Expected;
        }
    }
}
