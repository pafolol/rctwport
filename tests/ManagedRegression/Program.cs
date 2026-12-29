using System;
using System.IO;
using System.Reflection;
using Assets.Scripts.App.Threading;
using Rctw.Community;

MethodInfo run = typeof(ThreadedJob).GetMethod("Run", BindingFlags.NonPublic | BindingFlags.Instance);
var originalFailure = new IOException("Injected save write failure");
var failed = new TestJob(originalFailure);
var good = new TestJob(null);
var handoff = new WorkerFailures();

run.Invoke(good, null);
Check(good.IsDone && !good.WaitFor().MoveNext(), "Original successful worker must finish.");

try
{
    run.Invoke(failed, null);
    throw new Exception("Original worker should throw.");
}
catch (TargetInvocationException error) when (ReferenceEquals(error.InnerException, originalFailure))
{
    var waiter = failed.WaitFor();
    Check(!failed.IsDone && waiter.MoveNext() && waiter.MoveNext(),
        "Original failure leaves the waiter pending.");

    handoff.Record(failed, error.InnerException);
}

handoff.Rethrow(good);
try
{
    handoff.Rethrow(failed);
    throw new Exception("Expected the failure on the waiting thread.");
}
catch (InvalidOperationException error) when (ReferenceEquals(error.InnerException, originalFailure))
{
    Check(!failed.IsDone && !failed.Finished, "Failed worker must not enter successful completion.");
}
handoff.Clear(failed);
handoff.Rethrow(failed);
Console.WriteLine("Original worker failure reproduced and failure handoff verified.");

static void Check(bool condition, string message)
{
    if (!condition)
    {
        throw new Exception(message);
    }
}

sealed class TestJob : ThreadedJob
{
    private readonly Exception failure;
    public bool Finished { get; private set; }

    public TestJob(Exception failure)
    {
        this.failure = failure;
    }

    protected override void ThreadFunction()
    {
        if (failure != null)
        {
            throw failure;
        }
    }

    protected override void OnFinished()
    {
        Finished = true;
    }
}
