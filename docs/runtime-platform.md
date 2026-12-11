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

On x86-64, AArch64, and RV64 on Linux, and x86-64 and AArch64 on macOS and
Windows, the runtime starts workers on the first spawn. Up to two background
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
and artifact writes in `compiler/driver.goose` and `compiler/host_io.goose`.
The self-hosted Dew compiler (`self_host/`) uses the freestanding Dew driver in
`runtime/driver/` and reproduces its own Wasm and native artifacts byte for byte
against the Goose bootstrap and across self-rebuilds.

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
architecture. On `riscv64`, default builds target RV64GC with zero RVV 1.0 instructions
so scalar hardware (such as StarFive VisionFive 2) executes cleanly; pass `-Drvv=true`
to enable VLEN-agnostic RVV 1.0 auto-vectorization for counted scalar loops. macOS links `libSystem` and uses `MAP_JIT` for code publication.
Windows imports `kernel32.dll` and publishes code with `VirtualProtect` and
`FlushInstructionCache`. Dew's x86-64 functions use the System V ABI on Windows,
so foreign Win32 and Winsock2 functions go through ABI thunks in
`runtime/foundation/windows_abi.S` and `runtime/checked/windows_net_abi.S` that
receive Dew arguments and invoke the Microsoft x64 calling convention.
Native macOS and Windows checked runtimes provide full stdlib parity for console
streams, files/filesystem (`stdlib/files.dew`, `stdlib/fs.dew`), clocks
(`stdlib/time.dew`), CLI args/environment/cwd (`stdlib/args.dew`,
`stdlib/env.dew`), child processes (`stdlib/process.dew`), and IPv4/IPv6
TCP/UDP/DNS networking (`stdlib/net.dew`, `stdlib/sockets.dew`,
`stdlib/http.dew`). On Windows, `ws2_32.dll` (`runtime/checked/net_windows.dew`
and `windows_net_abi.S`) is linked **on demand** only when `ds_tcp_*`,
`ds_net_*`, or `ds_http_*` symbols are referenced, so non-network binaries stay
strictly `kernel32.dll`-only. Host TLS (`stdlib/tls.dew`) remains Linux-only;
macOS and Windows link `tls_unsupported.dew` (`tls_supported() == false`).
Desktop release archives for macOS and Windows ship native `dewdrop`, `dewbug`,
and `dewdis` binaries alongside the portable Python `dew` CLI wrapper and the
Wasm formatter/LSP bundle (native `dew`/`dewlink`/`dewtest`/`dewbench`/`dewfmt`
and `dewpkg` currently ship on Linux).
[Apple JIT documentation](https://developer.apple.com/documentation/apple-silicon/porting-just-in-time-compilers-to-apple-silicon)
[Win32 VirtualProtect documentation](https://learn.microsoft.com/en-us/windows/win32/api/memoryapi/nf-memoryapi-virtualprotect)

`link_wasm.py` uses WABT and Binaryen to compose the application with the runtime.
It uses the Facet 0.1 adapter for programs with Facet host imports alone and
defaults to WASI Preview 1. Use `--facet` to select the Facet adapter explicitly,
or `--wasi2` to emit a pure adapter-free WASI 0.2 command component with native
FS, streams, clocks, and IPv4/IPv6 TCP + UDP support.
For JavaScript/TypeScript ESM bundles, use `dew build -Dtarget=wasm-js`
(`scripts/link_wasm_js.py`).
On Linux, `link_native.py` keeps executables static and libc-free unless
`stdlib/tls.dew` (`ds_tls_*`) is linked (or `--host-tls` is passed), in which
case it links the host OpenSSL provider automatically.
[WASI Preview 1 specification](https://github.com/WebAssembly/WASI/tree/main/legacy/preview1)
[Facet 0.1 specification](https://github.com/jtenner/facet-spec/blob/becd879ae05c9b44d107ba0fb31c24f43fb521c8/SPEC.md)

`just check` and `just check-cross` audit that linked Linux fixtures have no
program interpreter or dynamic dependencies. `just check-wasm-runtime` runs
golden output and trap paths under Wasmtime with both bindings.
`just check-desktop` inspects the macOS and Windows imports and runs fixtures on
a matching host or on x86-64 Wine when supplied.
