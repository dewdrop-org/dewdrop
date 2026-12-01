# Native scoped task storage

The task build declares 2,304 zeroed bytes at `dd_task_state`. The storage
is aligned to 64 bytes. The task-free build omits the task unit.

| Offset | Contents |
| --- | --- |
| 0 | U32 lock state. 0 is free, 1 is held and 2 signals possible waiters |
| 4 | Atomic U32 pending count. All ones means shutdown |
| 8, 12, 16, 20 | U32 sleepers, live worker count, queue limit, started flag |
| 24 | U64 environment pointer for Linux |
| 32 | U64 free task mask |
| 40, 56, 72 | The owner and two worker local records |
| 88, 96 | Atomic U64 worker thread identities |
| 104, 128 | Platform worker records, 24 bytes each |
| 152 | 16 U32 queue entries |
| 224 | 64 task records, 32 bytes each |
| 2272 | 16-byte environment query buffer reserved for desktop bindings |

A local record holds the active context and a list of spare contexts. An
activation uses a 393,216-byte private mapping. Its checked context occupies
bytes 0 through 339455. The next pointer for the spare list is at 339456.
An inline child temporarily replaces the active context and restores the
parent when it finishes. The child inherits the parent's recursion depth.
Worker locals are accessed by the worker itself, and the owner reclaims
its own spare list at shutdown.

Each task record holds the atomic phase at 0, result at 4, entry address at
8, argument at 16, arity at 20 and recursion depth at 24. The phase encodes
free (0), queued (1), running (2), complete (3) and wait requested (4). Under the queue
lock, a free record transitions to queued and a queued record can be
claimed by either a worker or the joining caller. The executing thread
publishes the result with a release exchange to the complete phase. Join
acquires that phase before reading the result. It returns the record to
the free mask under the lock. A saturated queue, empty worker pool or
exhausted free mask runs the child inline. Completed inline handles
encode the result in their upper bits and have the low bit set.

A worker polls the pending word up to 2,048 times after completing a job.
A joiner polls the running phase up to 512 times. These bounded intervals
use CPU time to avoid entering the kernel when work or completion arrives
quickly. A longer idle interval enters the platform wait after the polls.
Before parking, a joiner claims the waiter phase with compare-and-exchange. Completion exchanges
the phase to complete with release ordering and wakes only a parked or
about-to-park joiner. The wait still compares the expected phase.

The queue lock guards queue slots, sleepers and the free mask. Shutdown
sets the pending count to its sentinel before waking workers. This value
change prevents a missed wakeup when a worker is entering the wait.
Linux worker records contain the U64 self-addressed TLS identity at 0,
U32 TID at 8 and U64 stack reservation at 16. Worker coordination uses
private futexes. Join uses the kernel's shared `CHILD_CLEARTID` futex and
releases the stack only after the TID clears.
