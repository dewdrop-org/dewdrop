# Dewdrop runtime platform contract

The [freestanding Dew foundation](runtime-foundation.md) documents the new standalone build and the remaining migration.

Dewdrop's checked runtime owns root layout and extents, scratch and aggregate lifetimes,
callback permits, code leases, trap messages, and staged output. Platform bindings
provide these services to that runtime.

| Service | Contract |
| --- | --- |
| Reserve memory | Reserve a zero-filled, 64 KiB-granular region as data or future code. The address must remain stable through commit and use. The matching release returns the whole reservation to the platform. |
| Commit memory | Make an aligned subrange of a reservation accessible for reading and writing. Code preparation uses this service before publication. |
| Publish code | Synchronize the instruction cache where necessary and transition prepared code from writable to executable. The runtime publishes each reservation once and keeps it alive while leased. |
| Write | Write an entire byte span to stdout or stderr, retrying partial writes and interruptions. Report failure if the span cannot be written. |
| Exit | Terminate the process with the supplied status. Traps exit with status 70. |
| Spawn probe | Run one callback on a foreign thread and wait for it to finish. The checker uses this service to verify that a callback permit cannot cross threads. The probe supplies its own foreign thread independently of the scoped task executor. |

Native startup supplies the arguments and establishes a per-thread identity for
the callback gate. Linux provides its own `_start` and uses five common syscalls
for reservation, protection, release, output, and termination. x86-64 setup uses
`arch_prctl` to install the owner thread key. RV64 publication uses
`riscv_flush_icache` so code remains valid across migration. The Linux foreign
thread probe lives in the checker. Buffer copies, zeroing, integer formatting, profile validation,
and compiler passes live outside the platform files.

In Wasm, reservation and commit are bounded linear-memory operations. Native
code publication is unavailable, and the standard command profile has one
execution thread. A host that exposes an embedder callback is responsible for
maintaining its own thread and reentrancy boundary.

### Native scoped task executor

On x86-64 and AArch64, the Linux, macOS, and Windows runtimes start workers
on the first spawn. Up to two background
workers reuse 1 MiB native stacks and a bounded queue of 16 pending jobs. The
calling thread may execute a new task inline when the queue or the pool of
64 task records fills. A join can claim a queued child before waiting.

Linux starts workers with guarded stack mappings and waits on futexes.
macOS uses pthreads and Windows uses Win32 threads. Desktop workers use
OS-provided stack guards and wait on condition variables. At command exit
the owner checks that all task records have been reclaimed and joins the
background workers.

Each active task has its own checked scratch and aggregate arena. The
executor reuses completed task contexts on the same thread. It preserves
the parent's context when a join runs a child inline and passes the caller's
recursion depth to the child. Callback permits remain bound to the command
owner. The self-hosted compiler restricts tasks to a scalar input and scalar
output and checks the call graph for foreign calls.

Set `DEW_TASK_WORKERS` to 0, 1, or 2 and `DEW_TASK_QUEUE` to a capacity from
1 through 16 to tune or test scheduling. Zero workers runs tasks inline.
Run `just check-scoped-tasks` with the dependencies from
`requirements-check.txt` to exercise worker scheduling and WASI serial
semantics. The test also cross-links task probes for the desktop targets.
On a desktop host, select the host compiler with `SELF_HOST_PLATFORM`.
The test uses QEMU for Linux AArch64 when available on a Linux host. The
`WINE` variable can point to a launcher for Windows x86-64 probes. Run `python3 scripts/benchmark_scoped_tasks.py` to compare
direct calls, inline tasks, and the worker pool on a pair of integer kernels.
The benchmark reports wall time per pair and peak process RSS.

The Goose bootstrap driver keeps argument processing, source I/O, diagnostics,
and artifact writes in `compiler/driver.goose` and `compiler/host_io.goose`. The
Dew-written compiler slice accepts source bytes and returns artifact bytes through
host functions. Its lexer and constant unsigned-integer Wasm compiler have
differential checks against the Goose bootstrap.

## Linking commands

```sh
mise install
just
build/dewdrop -Dtarget=x86_64 fixtures/scalars.dew build/scalars.o
python3 scripts/link_native.py linux-x86_64 build/scalars.o build/scalars
build/dewdrop -Dtarget=wasm32-wasi fixtures/scalars.dew build/scalars.wasm
python3 scripts/link_wasm.py build/scalars.wasm build/scalars-wasi.wasm
wasmtime build/scalars-wasi.wasm
```

The native linker also takes `linux-aarch64`, `linux-riscv64`, `macos-x86_64`,
`macos-aarch64`, `windows-x86_64`, and `windows-aarch64` for objects of the matching
architecture. macOS links libSystem and uses `MAP_JIT` for code publication.
Windows imports kernel32 and publishes code with `VirtualProtect` and
`FlushInstructionCache`. Dew's x86-64 functions use the System V ABI on Windows,
so foreign Win32 functions need a shim that receives Dew arguments and calls the
Win32 function with the system ABI.
[Apple JIT documentation](https://developer.apple.com/documentation/apple-silicon/porting-just-in-time-compilers-to-apple-silicon)
[Win32 VirtualProtect documentation](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualprotect)

`link_wasm.py` uses WABT and Binaryen to compose the application with the runtime.
It uses the Facet 0.1 adapter for programs with Facet host imports alone and
defaults to WASI Preview 1. Use `--facet` to select the Facet adapter explicitly.
Both builds expose the same command entry point and use linear memory for
memory services.
[WASI Preview 1 specification](https://github.com/WebAssembly/WASI/tree/main/legacy/preview1)
[Facet 0.1 specification](https://github.com/jtenner/facet-spec/blob/becd879ae05c9b44d107ba0fb31c24f43fb521c8/SPEC.md)

`just check` and `just check-cross` audit that linked Linux fixtures have no
program interpreter or dynamic dependencies. `just check-wasm-runtime` runs
golden output and trap paths under Wasmtime with both bindings.
`just check-desktop` inspects the macOS and Windows imports and runs fixtures on
a matching host or on x86-64 Wine when supplied.
