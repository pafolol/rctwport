using System;
using System.Collections.Generic;

namespace Rctw.Community
{
    internal sealed class WorkerFailures
    {
        private sealed class Entry
        {
            public WeakReference Job;
            public Exception Error;
        }

        private readonly List<Entry> entries = new List<Entry>();

        public void Record(object job, Exception error)
        {
            lock (entries)
            {
                RemoveEntries(job);
                entries.Add(new Entry { Job = new WeakReference(job), Error = error });
            }
        }

        public void Clear(object job)
        {
            lock (entries)
            {
                RemoveEntries(job);
            }
        }

        public void Rethrow(object job)
        {
            lock (entries)
            {
                foreach (Entry entry in entries)
                {
                    if (ReferenceEquals(entry.Job.Target, job))
                    {
                        throw new InvalidOperationException("RCTW save worker failed.", entry.Error);
                    }
                }
            }
        }

        private void RemoveEntries(object job)
        {
            entries.RemoveAll(delegate(Entry entry)
            {
                object target = entry.Job.Target;
                return target == null || ReferenceEquals(target, job);
            });
        }
    }
}
