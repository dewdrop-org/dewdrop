# Native scoped task storage

The task build declares 2,304 zeroed bytes at `dd_task_state`. The storage
is aligned to 64 bytes. The task-free build omits the task unit.

| Offset | Contents |
| --- | --- |
| 0 | U32 lock state. 0 is free, 1 is held and 2 signals possible waiters |
| 4 | Atomic U32 pending count. All ones means shutdown |
| 8, 12, 16, 20 | U32 sleepers, atomic U32 live worker count (0..16), queue limit (1..16), started flag |
| 24 | U64 environment pointer for Linux |
| 32 | U64 free task mask |
| 40, 56, 72 | The owner and inline worker 0..1 local records |
| 88, 96 | Atomic U64 inline worker 0..1 thread identities |
| 104, 128 | Platform inline worker 0..1 records, 24 bytes each |
| 152 | 16 U32 queue entries |
| 216 | Atomic U64 auxiliary page address (64 KiB, allocated on demand for workers 2..15 or debug-inspection generations) |
| 224 | 64 task records, 32 bytes each |
| 2272 | U64 retired task slot mask (slots retired before 32-bit generation wraparound) |

When more than 2 workers are requested (`DEW_TASK_WORKERS` up to 16, default 2)
or debug inspection is active with workers, `task_start` maps one zeroed 64 KiB
auxiliary page stored at offset 216 and `task_shutdown` releases it after
joining all workers. Inside the auxiliary page, offsets 0..223 hold worker
2..15 local records (16 bytes each), offsets 256..367 hold atomic U64 worker
2..15 thread identities, offsets 384..719 hold platform worker 2..15 records
(24 bytes each), and offsets 768..1023 hold 64 U32 generation counters for
debug-inspection builds (leaving task record offset 28 free for the debugger's
`task_runtime_index`).

A local record holds the active context and a list of spare contexts. An
activation uses a 393,216-byte private mapping. Its checked context occupies
bytes 0 through 369151. The next pointer for the spare list is at 369152.
An inline child temporarily replaces the active context and restores the
parent when it finishes. The child inherits the parent's recursion depth.
Worker locals are accessed by the worker itself, and the owner reclaims
its own spare list at shutdown.

Each task record holds the atomic phase at 0, result at 4, entry address at
8, argument at 16, arity at 20, recursion depth at 24, and generation (release)
or `task_runtime_index` (debug inspection) at 28. Both release and debug-inspection
builds encode queued handles as `(generation << 32) | ((slot + 1) << 1)`, advance
the slot's 32-bit generation on spawn and collection, and permanently retire a
slot into the retired mask at offset 2272 before its 32-bit generation can wrap.
The phase encodes free (0), queued (1), running (2), complete (3) and wait requested (4). Under the queue
lock, a free record transitions to queued and a queued record can be
claimed by either a worker or the joining caller. The executing thread
publishes the result with a release exchange to the complete phase. Join
acquires that phase before reading the result. It returns the record to
the free mask under the lock. A saturated queue, empty worker pool or
exhausted free mask runs the child inline. Completed inline handles
encode the result in their upper bits and have the low bit set.

A worker polls the pending word up to 2,048 times after completing a job.
A joiner polls the running phase up to 256 times (with `cpu_pause()`). These bounded intervals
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
