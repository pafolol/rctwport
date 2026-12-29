using System;
using System.IO;
using System.Reflection;
using System.Runtime.CompilerServices;
using BepInEx;
using HarmonyLib;
using UnityEngine;

namespace Rctw.Community
{
    [BepInPlugin("rctw.community.diagnostics", "RCTW Diagnostics", "0.1.0")]
    public sealed class Diagnostics : BaseUnityPlugin
    {
        private readonly object logLock = new object();
        private string exceptionLog;

        private void Awake()
        {
            exceptionLog = Path.Combine(Paths.BepInExRootPath, "RctwExceptions.log");
            Application.logMessageReceivedThreaded += OnUnityLog;
            AppDomain.CurrentDomain.UnhandledException += OnUnhandledException;
            Logger.LogInfo("RCTW diagnostics active on Unity " + Application.unityVersion);
        }

        private void Start()
        {
            if (Config.Bind("Gameplay", "FixEmptyCustomJunctions", false,
                "Use the original regular contour builder when custom junction classification finds no outlines.").Value)
            {
                try
                {
                    PathContourPatch.Install(FindGameAssembly(), Logger);
                }
                catch (Exception error)
                {
                    Logger.LogError(error);
                }
            }

            if (Config.Bind("Diagnostics", "ParkLoadTrace", false,
                "Log the original game's park load and restore stages.").Value)
            {
                try
                {
                    ParkLoadTrace.Install(FindGameAssembly(), Logger);
                    Logger.LogInfo("Park load trace enabled.");
                }
                catch (Exception error)
                {
                    Logger.LogError(error);
                }
            }

            if (Config.Bind("Diagnostics", "PathRestoreTrace", false,
                "Log each path reconstruction operation during park restore.").Value)
            {
                try
                {
                    PathRestoreTrace.Install(FindGameAssembly(), Logger);
                }
                catch (Exception error)
                {
                    Logger.LogError(error);
                }
            }

#if RCTW_PARK_REPRO
            StartCoroutine(ParkLoadReproduction.Run(Logger));
#endif

            if (Config.Bind("Diagnostics", "HarmonySmokeTest", false,
                "Try a Harmony detour against a diagnostic method.").Value)
            {
                VerifyHarmony();
            }

            if (Config.Bind("Experimental", "SaveWorkerFailureHandoff", false,
                "Abort failed autosaves on the main thread and report the original exception.").Value)
            {
                try
                {
                    SaveWorkerPatch.Install(FindGameAssembly());
                    Logger.LogInfo("Experimental save worker failure handoff enabled.");
#if RCTW_REGRESSION
                    SaveWorkerScenario.Verify(() => Logger.LogInfo(
                        "PASS: original Unity save worker reports its failure to the main-thread waiter."));
#endif
                }
                catch (Exception error)
                {
                    Logger.LogError(error);
                }
            }
        }

        private static Assembly FindGameAssembly()
        {
            foreach (Assembly assembly in AppDomain.CurrentDomain.GetAssemblies())
            {
                if (assembly.GetName().Name == "Assembly-CSharp")
                {
                    return assembly;
                }
            }
            throw new InvalidOperationException("Unity has not loaded the game assembly.");
        }

        private void OnDestroy()
        {
            Application.logMessageReceivedThreaded -= OnUnityLog;
            AppDomain.CurrentDomain.UnhandledException -= OnUnhandledException;
        }

        private void OnUnityLog(string message, string stack, LogType type)
        {
            if (type == LogType.Exception || type == LogType.Error || type == LogType.Assert)
            {
                WriteException(type + ": " + message + Environment.NewLine + stack);
            }
        }

        private void OnUnhandledException(object sender, UnhandledExceptionEventArgs args)
        {
            WriteException("Unhandled managed exception (terminating: " + args.IsTerminating
                + "): " + args.ExceptionObject);
        }

        private void WriteException(string message)
        {
            lock (logLock)
            {
                try
                {
                    File.AppendAllText(exceptionLog, DateTime.UtcNow.ToString("o") + " "
                        + message + Environment.NewLine);
                }
                catch (IOException error)
                {
                    Console.Error.WriteLine(error);
                }
                catch (UnauthorizedAccessException error)
                {
                    Console.Error.WriteLine(error);
                }
            }
        }

        private void VerifyHarmony()
        {
            const BindingFlags flags = BindingFlags.NonPublic | BindingFlags.Static;
            MethodInfo original = typeof(Diagnostics).GetMethod("SmokeTarget", flags);
            MethodInfo postfix = typeof(Diagnostics).GetMethod("SmokePostfix", flags);
            Harmony smokeTest = new Harmony("rctw.community.diagnostics.smoke");
            try
            {
                smokeTest.Patch(original, postfix: new HarmonyMethod(postfix));
                int result = (int)original.Invoke(null, new object[] { 41 });
                if (result != 42)
                {
                    throw new InvalidOperationException("Harmony smoke test returned " + result);
                }
                Logger.LogInfo("Harmony detour smoke test passed.");
            }
            catch (Exception error)
            {
                Logger.LogError(error);
            }
            finally
            {
                smokeTest.Unpatch(original, HarmonyPatchType.Postfix, smokeTest.Id);
            }
        }

        [MethodImpl(MethodImplOptions.NoInlining)]
        private static int SmokeTarget(int value)
        {
            return value;
        }

        private static void SmokePostfix(ref int __result)
        {
            __result++;
        }
    }
}
