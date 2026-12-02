# Production runtime migration

> **Note (post-migration updates):** The tables and measurements below preserve the original Zig-to-Dew runtime migration checkpoint (`90ead0f9`–`b8fc8235`). Since that milestone, Dewdrop has added first-class self-hosted **Linux RV64** (`riscv64` / `riscv64-fp16` with RVV 1.0 and scoped tasks), **`wasm32-js`** ESM bundles, pure adapter-free **WASI 0.2** (`--wasi2`), **host TLS 1.3** (`stdlib/tls.dew`), up to **32 function parameters**, and **40-file** self-host builds (~102 ms Wasm / ~107 ms x86-64, 1,984 KiB RSS — see [`docs/retained-tape-scaling.md`](retained-tape-scaling.md#full-compiler-self-build-2026-12-02)).

The migration starts from `90ead0f9`, the head of PR #10 with all 16 checks passing. Use the [foundation design](runtime-foundation.md) for machine and platform contracts and the [dependency inventory](runtime-inventory.md) for the inventory of primitives and platform calls. This ledger tracks the normal application and compiler build paths.

| Dependency | Current owner | Dew replacement | Public contract | Build path | Tests | Status |
| --- | --- | --- | --- | --- | --- | --- |
| Serial checked aggregates, references, and arenas | `checked.zig`, `checked_serial.zig` | Shared freestanding scalar routines over explicit slot and context storage | `dd_mark`, `dd_restore`, `dd_array*`, `dd_{object,replace,copy,region,ref_*,view_*}` and generation encoding | Native object and Wasm runtime module | Scratch, growable arrays, references, recursive aggregates, stale handles | Production Dew |
| Checked roots, command lifecycle, output, and traps | `checked.zig`, `bridge.S`, `wasm/platform.zig`, `wasm/command.wat` | Dew root and command policy with existing entry and root-memory adapters | `dd_main`, `dd_wasm_run`, `dd_{reserve,check,field_address,length,emit}`, guards and exact trap diagnostics | Native startup and Wasm command linker | Golden hard slice, trap modes, output, root bounds, recursion | Production Dew |
| Callback permits and executable code leases | `checked.zig`, `bridge.S`, architecture-specific publication | Dew permit stack and code state machine; retained typed bridge | `dd_{enter,leave,callback,depth}`, `dd_code_*`, command owner identity and bridge ABI | Native and Wasm runtime; native-only code | Register, callback and foreign-thread probes; lease status and code publication | Production Dew |
| Native VM, TLS, output and worker wrappers | `platform.zig`, `macos/platform.zig`, `windows/platform.zig`, Linux assembly | Existing foundation bindings and small platform adapters, with checked startup | Stable reservations and per-thread identity, partial writes, JIT publication, exit status | ELF, Mach-O with SDK, COFF with system imports | Native and emulated platform probes, final symbols/imports | Production Dew |
| Compiler driver, argument parsing and source cache | `compiler_host.zig`, `compiler_options.zig`, `compiler_wasi.zig`, platform compiler I/O and `wasm/compiler_input.zig` | Dew option, source-window, scanner and output policy over positional I/O; existing Windows argument parser | `dh_*` services, options record, packed output, exact diagnostic and exit conventions | Native and WASI self-host build and rebuild | Large and multi-file input, UTF paths, short read, output failure, fixed point | Production Dew |
| Task queue, workers, and local contexts | `tasks.zig`, `tasks_linux.zig`, `tasks_desktop.zig`, checked task hooks | Dew scheduler over native atomics and worker adapters; Wasm serial tasks | Scoped join, inline execution, task context reuse, environment configuration, shutdown | Select task code from emitted task imports | Scoped task suite, reclamation, benchmark, native desktop execution | Production Dew |
| Byte views, UTF-8, binary codecs | `stdlib/memory.zig`, `bytes.zig`, `codecs.zig` and Zig `std.unicode`, `std.base64`, `std.fmt` | Shared byte range and capacity helpers with Dew validation, encoding and decoding | `ds_*` results, capacity and logical-length rollback | Runtime stdlib export set | Bytes, UTF-8, hex, Base64 | Production Dew |
| JSON and URL parsing | `stdlib/json.zig`, `url.zig` and Zig `std.json`, ASCII, UTF and IPv6 parsers | Dew parsing and validation | `ds_*` results and byte ranges, fixed-buffer limits | Runtime stdlib export set | Existing JSON and URL fixtures, malformed input | Production Dew |
| File and clock services | `stdlib/files.zig`, `time.zig`, Zig Linux and WASI wrappers and formatting | Dew transfer, cleanup and time arithmetic over platform bindings | Linux and WASI support, EOF and error sentinels, supported time range | Runtime stdlib export set | File failure and rollback, time limits and format | Production Dew |
| Socket tables, transport, DNS and HTTP | `stdlib/net.zig`, `linux_tcp.zig`, `wasi_tcp.zig`, `http.zig` and Zig OS, byte and parser helpers | Dew connection and resolver policy, protocol parsing, WASI resource ownership and fixed canonical ABI adapters | Existing Linux and WASI support, resource drops, error and EOF behavior | Runtime stdlib export set and Wasm component linker | Loopback TCP and HTTP, resolver fixtures, canonical ABI and final imports | Production Dew |
| Runtime object and module builds, system support and test archives | `native_link.py`, `link_native.py`, `link_wasm.py`, runtime Zig pins, test and benchmark scripts | Dew emission, Clang assembly/test probes, platform linkers and SDKs, llvm-ar, WABT, Binaryen, wasm-tools | Target object ABI, ELF without interpreter, desktop entry symbols, Wasm memory ordering | Ordinary linkers, tests, benchmarks | Artifact audit and clean builds | Production Dew |
| Bootstrap, CI and packaging | `justfile`, `build_self_host.py`, `.mise.toml`, Actions workflows and release instructions | Source Goose bootstrap, production Dew runtime/host, explicit non-Zig tools and native CI | Deterministic rebuild, supported package artifacts and smoke tests | Normal source build and release | Clean no-Zig job, parity, fixed point, extracted package smoke tests | Production Dew |

The reference checkout is archived under `build/migration-reference/` at `90ead0f9`. Its test output is captured in `build/migration-reference-checks.log`. New artifacts use separate build directories. RV64 self-host emission, the Windows ARM64 compiler driver, and Wasm threads remain outside the supported matrix.

## Serial checkpoint

The reference passed `just check`, `check-cross`, `check-wasm-runtime`, `check-scoped-tasks`, and `check-self-host-native-rebuild`. The separate standard-library run supplied a WASI Preview 1 adapter and passed all modules, including loopback sockets and HTTP, plus compiler output parity. The task benchmark used five samples per setting. Its reference output is in `build/migration-reference-tasks.json`.

Run `just check-checked-runtime --require-emulators` to build and test ordinary programs with the serial Dew runtime. Pass `--dew build/dewdrop-dew` to exercise the same runtime sources compiled by the Dew front end. Linux x86-64 ran natively and Linux AArch64 and RV64 ran under QEMU. RV64 used the Goose bootstrap. WASI Preview 1 and Facet ran under Wasmtime. The suite checks the golden root output, trap status and text, native stats, growable-array lifetimes and UTF-8 ranges. It audits the final ELF for undefined symbols and dynamic dependencies.

The normal Linux, desktop, and Wasm linkers build the production checked runtime from Dew using `build/dewdrop` by default. The `--runtime-bootstrap COMPILER` and `--runtime-dew COMPILER` selectors choose a different compiler build. The same source lists drive the initial build, the self-host upgrade, and the application runtime.

The selected Dew runtime passes `-Dvectors_enabled=true` by default. Pass `-Dvectors_enabled=false` for the SWAR path. The SIMD implementation uses JSON-AS's approach of classifying a wide block before examining special lanes, adapted from UTF-16 string scanning to UTF-8 checked byte views. The SWAR implementation scans eight byte slots at once. Both validate boundary-crossing sequences without reading beyond the view. [JSON-AS SIMD string scanner](https://github.com/JairusSW/json-as/blob/c8910f03bff5f1b5b58b8dcb9f1258444190ee09/assembly/deserialize/simd/string.ts#L298)

## Production verification

The clean source build used upstream Goose v2026.4. The source bootstrap
built the initial compiler and runtime. The resulting Dew compiler rebuilt
the compiler and runtime, then the existing parity checks compared the
emitted fixtures and complete compiler artifacts. The CI run traced
process creation during the source bootstrap and checked that the checkout
contained no Zig sources. The native and WASI packages were extracted into
temporary locations and their compiler smoke tests ran there.
[Compiler and release CI](https://github.com/jtenner/dewdrop/actions/runs/46548232426)

| Target | Compile | Link | Execute | Production-runtime tests | Compiler-driver tests | Packaging |
| --- | --- | --- | --- | --- | --- | --- |
| Linux x86-64 | Goose, Dew | ELF | Native | Checked, stdlib, sockets, callback and code lease, native tasks | Native, rebuild and fixed point | Native package and extracted smoke |
| Linux ARM64 | Goose, Dew | ELF | Native CI and QEMU | Checked, ABI and emitted executable probes | Native compiler and output parity | Native package and extracted smoke |
| Linux RV64 | Goose | ELF | QEMU | Checked, foundation and cross-target probes. Scoped tasks unavailable. | Unsupported | Compiler package unavailable |
| macOS x86-64 | Goose, Dew | Native SDK | Native CI | Foundation, checked, native tasks | Native compiler and output parity | Native package and extracted smoke |
| macOS ARM64 | Goose, Dew | Native SDK | Native CI | Foundation, checked, native tasks | Native compiler and output parity | Native package and extracted smoke |
| Windows x86-64 | Goose, Dew | COFF and system DLL imports | Native CI | Foundation, checked, native tasks | Native compiler and output parity | Native package and extracted smoke |
| Windows ARM64 | Goose, Dew | COFF and system DLL imports | Native CI | Foundation, checked, native tasks | Unsupported | Compiler package unavailable |
| Wasm WASI Preview 1 | Goose, Dew | Command module | Wasmtime | Checked, SIMD and SWAR UTF-8, stdlib, serial tasks | WASI compiler, positional I/O, rebuild and parity | WASI compiler package and extracted smoke |
| Wasm WASI component sockets | Goose, Dew | Component and command adapter | Wasmtime | Loopback transport and resource ownership, plus a synthetic canonical ABI test | Compiler uses Preview 1 | Component construction tested |
| Wasm Facet | Goose, Dew | Linked module | Facet fixture host under Wasmtime | Exact imports, multi-result host adapter, distinct memories and checked command | Compiler uses Preview 1 | Linked module tested |

Desktop foundation and production-runtime execution ran on all four native
desktop runners. These checks are separate from the compiler-driver jobs.
[Foundation and native runtime CI](https://github.com/jtenner/dewdrop/actions/runs/46548232428)

From a clean checkout with the configured tools and Python requirements
installed, run the Linux source bootstrap and rebuild gate with the
following commands. The real component-socket test also needs
`DEW_WASI_SOCKETS_ADAPTER` set to the Preview 1 command adapter pinned in CI.

```bash
just self-host
just check check-bootstrap check-encoders check-cross check-output-parity
just check-wasm-runtime check-desktop check-foreign-imports check-scoped-tasks
just check-stdlib-modules --check-wasi-compiler
just check-checked-runtime --require-emulators --dew build/dewdrop-dew
python3 scripts/check_wasi_socket_abi.py --dew build/dewdrop-dew
just check-self-host-native-rebuild
just release-linux
python3 scripts/package_release.py build/dewdrop-dew-stripped build/dewdrop-linux-x86_64.zip
python3 scripts/package_release.py build/self-rebuild/dewdrop.wasi.wasm build/dewdrop-wasi.zip --wasi
```

The supported application and compiler build paths have no remaining Zig
dependency. The reference checkout and paired runs are migration evidence.

## Performance measurements

Measurements are from the Linux x86-64 release build on a Ryzen 7 8845HS.
Each compiler sample built the complete multi-file self-host source to
Wasm. Both executables used the same compiled compiler code and produced
byte-identical output. Seven recorded runs per build alternated on one
pinned core after two warmups.

| Runtime | Compiler wall time, median | Sample range | Peak RSS observed |
| --- | ---: | ---: | ---: |
| Zig reference | 100.42 ms | 100.24–104.03 ms | 1.57 MiB |
| Production Dew checkpoint | 227.37 ms | 226.90–230.10 ms | 1.64 MiB |

The optimized release compiler batches row appends and packs retained tapes
in the Dew driver. The upstream Goose x86-64 emitter inlines bounded
freestanding helpers and reduces scalar register traffic. The table below
uses the extracted Linux x86-64 release package built by `just release-linux`
at `b8fc8235`. The repeated run on the frozen reference inputs controls for
changes in the compiler source. The release and the separately Dew-rebuilt
compiler both reproduced the Zig reference's output on each input set.

| Input and compiler | Median wall time | Sample range | Peak RSS observed |
| --- | ---: | ---: | ---: |
| Frozen source, Zig reference | 100.69 ms | 100.30–102.43 ms | 1,642,496 bytes |
| Frozen source, Dew release | 128.62 ms | 127.04–131.88 ms | 1,900,544 bytes |
| Current source, Zig reference | 99.79 ms | 99.66–102.45 ms | 1,638,400 bytes |
| Current source, Dew release | 126.02 ms | 125.79–126.59 ms | 1,900,544 bytes |
| Current source, Dew-rebuilt compiler | 215.19 ms | 214.47–222.83 ms | 1,900,544 bytes |

The revised Linux release budgets are 150 ms median and 2,000,000 bytes
peak RSS. The release met both on the frozen and current sources. The
Dew-rebuilt compiler passed the fixed-point and memory checks and exceeded
the wall-time budget. Its compilation path currently uses the simpler
self-host native emitter.

To measure the current source on the same core after `just release-linux`,
run the following commands in Bash. The monitor prints elapsed nanoseconds
and peak RSS in bytes to stderr.

```bash
cc -O2 scripts/measure_process.c -o build/measure-process
mapfile -t dewdrop_sources < <(sed 's|^|self_host/|' self_host/sources.txt)
taskset -c 8 build/measure-process build/dewdrop-dew-stripped \
    -Dtarget=wasm32-wasi "${dewdrop_sources[@]}" > build/timed.wasm
```

Other paired timings below were collected during the individual module
ports, with equivalent release configurations for each pair. They describe
those checkpoints.

| Workload | Zig median | Dew median | Zig / Dew peak RSS |
| --- | ---: | ---: | ---: |
| Task, 8192 steps, one worker | 9.47 µs | 9.09 µs | — |
| Task, 8192 steps, two workers | 9.15 µs | 9.36 µs | — |
| JSON parse and compact, 100 × 600 objects | 65.25 ms | 115.63 ms | 724 / 700 KiB |
| Base64 encode, 30 × 64 KiB | 15.17 ms | 11.55 ms | 924 / 704 KiB |
| Base64 decode, 30 × 64 KiB | 10.11 ms | 12.06 ms | 732 / 704 KiB |
| Hex encode, 30 × 64 KiB | 17.68 ms | 14.85 ms | 960 / 796 KiB |
| Hex decode, 30 × 64 KiB | 9.29 ms | 7.44 ms | 704 / 704 KiB |

The JSON runs ranged from 63.3 to 66.8 ms on Zig and 114.0 to 117.5 ms on
Dew. The task results use five paired samples. The zero-work task benchmark
is especially sensitive to scheduling. It measured 0.46 / 0.30 µs on Zig
and 0.56 / 0.58 µs on Dew for one / two workers.
