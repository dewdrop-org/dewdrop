# Linux runtime inspection

Build with `scripts/build_debug.py --debug-runtime inspect` to link the Linux
x86-64 inspection runtime. Both compilers also mark their direct output when
given `--debug-runtime=inspect`. Static debug information and runtime inspection
are independent build options. The native link path reads the object's marker.

## Checked failures

In stock LLDB, set `breakpoint set --name dd_debug_checked_fault` before running
an inspection build. Register `edi` carries the checked failure code on Linux
x86-64. The backtrace and the user frame are available at the hook. Continue
from the hook to run the runtime's normal failure message and exit path.

For `fixtures/debug/native/failure.dew`, the hook reports code 38. The source
frame is at the assertion on line 3, with `input = 41` and `before = 42`. After
continuation the program reports `trap: assertion failed` and exits with 70.

## Runtime descriptor and checked reads

`dd_debug_descriptor_v1` identifies the runtime ABI through its magic, version,
fixed extent, field layout fingerprint, pointer width, byte order, and feature
bits. It locates the owner context, inspection registry, and fault hook in the
loaded image. Associate the descriptor with that image's build ID. The layout
definitions in `scripts/debug_runtime_layout.py` generate the descriptor bytes,
assembly constants, and Dew task-layout helper source. The generated source is
mapped under `<dew-generated>`.

`scripts/dew_debug_runtime.py` reads a stopped process through a supplied
read-only memory function. It validates checked-reference generation and
identity, bounds, current backing storage, exact record strides, code lease
generation, and task publication state. Array pages report logical element
counts and read at most 256 items. The reader decodes 64-bit numbers as exact
integers. Keep addresses and identities tied to the debugger's current stop.

The inspection build guards checked mutation entry points with an update
counter per context. A read during a guarded operation reports that the context
is being updated. The reader checks that word and returns immediately. Linux
release linking uses the original entry points and runtime bytes.

## Task ownership and stops

The registry tracks live tasks independently of reusable runtime slots,
including tasks that run inline. An identity increments at spawn. The records
keep logical parent task, enclosing same-thread task, input and result, entry
address, spawn return address, and execution state. Completed and joined tasks
have no live native frames. The history holds the latest 128 joined records in
join order and counts dropped records. Up to 896 live records fit in the
inspection table. When that table is exhausted, inspection reports the limit
and the target task executor continues.

A Linux task record uses the OS thread ID from `gettid`. A task owns frames
on that thread whose canonical frame addresses descend below its
`task_execute` frame boundary. For nested inline tasks, choose the lowest such
boundary. The boundary itself belongs to the enclosing activation. The owner
context uses the stack extent captured by the command entry. Registry updates
carry an odd publication sequence and context transitions have an explicit
state, so a frozen partial update reports unavailable state.

`dd_debug_task_announced` runs after identity publication and before the task
can enter a worker queue or start inline. `dd_debug_task_entry` marks a live
context before user code, and `dd_debug_task_completion` follows retirement.
The matching task ID is the first argument at each hook. These hooks let a
debugger follow one task creation even when another uses the same source site.

## Qualification

`python3 scripts/check_native_runtime.py` uses LLDB's frame and memory APIs.
It checks the source stack before exit, typed storage after moving a wide
array, stale references, interrupted mutations, inline child and parent
contexts, task announcement and entry, worker contexts, and bounded history.
The separate ABI probes exercise queue saturation, joining work on the
caller, and exhausting and reusing the 64 runtime slots.

The editor service is the next package. This runtime contract supplies
locations and transition events for its inspection and stepping operations.
