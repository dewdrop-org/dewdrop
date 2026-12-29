# Testing, Benchmarking, Targets, Linking & Foreign Functions

This guide covers everything you need to test, benchmark, format, cross-compile, link, debug, and integrate Dew programs with C libraries, WebAssembly hosts, JavaScript/TypeScript ESM, and locked packages.

---

## 1. First-Class Testing (`dew test`)

Declare tests anywhere in a non-freestanding `.dew` file with `test "description" { ... }`:

```dew
fn factorial(n: U32) -> U32 {
    var acc = 1u32
    var i = 2u32
    while i <= n {
        acc = acc * i
        i = i + 1
    }
    acc
}

test "factorial computes 5!" {
    assert(factorial(5) == 120)
}

#feature(runtime == "wasmtime")
test "only runs under Wasmtime" {
    assert(factorial(0) == 1)
}
```

### How `dew test` discovers and executes tests (Polyglot: Dew, Rust/Cargo, Zig, K1)

1. **Automatic project discovery:** If you pass no file paths, `dew test` walks upward from the current directory to the nearest `dew.json` (falling back to the current directory) and collects `src/**/*.dew` (or `<root>/*.dew`) plus `tests/**/*.dew`. If no `.dew` project is found and a `Cargo.toml` exists (or `--cargo Cargo.toml` is passed), `dew test` automatically discovers the Rust crate entry (`[lib].path`, `src/lib.rs`, or `src/main.rs`) and runs its `#[test]` suite.
2. **Explicit file lists & polyglot test discovery:** Pass `.dew`, `.rs`, `.zig`, or `.k1` files directly—`dew test` discovers Dew `test "..."`, Rust `#[test]` (including Cargo `[dev-dependencies]`), Zig `test "..."`, and K1 test cases, automatically expanding imports and attaching language runtimes (`rust_rt.dew`, `zig_rt.dew`, `k1_rt.dew`) and stdlib modules (`--no-auto-stdlib` to opt out):
   ```sh
   ./dew test app.dew
   ./dew test --cargo Cargo.toml
   ./dew test main.rs
   ./dew test main.zig
   ./dew test app.k1
   ```
3. **Compilation & isolation:** The runner invokes `<compiler> --test` once to compile all active tests into exported test entries (suppressing `main`/`run`), then links and executes each test in its own fresh process in source order. Returning normally passes; trapping (including `assert(false)`) fails that test and continues running the remaining tests.

### Selecting test targets and runtimes

| Command | Target | Runner |
| --- | --- | --- |
| `./dew test` | Host native (`x86_64`, `aarch64`, or `riscv64`) | Native executable |
| `./dew test --target=wasm32-wasi` | `wasm32-wasi` (`wasm-wasi` alias accepted) | `wasmtime` (Preview 1) |
| `./dew test --target=wasm32-wasip2` | `wasm32-wasi` linked with `--wasi2` (`wasm-wasip2`, `wasi2` aliases accepted) | `wasmtime` (pure adapter-free WASI 0.2) |
| `./dew test --runner=wasmtime` | Automatically selects `wasm32-wasi` | `wasmtime` |
| `./dew test --runner=slipstream` | Automatically selects `wasm32-wasi` | `slip` (or `$DEW_SLIPSTREAM`) |
| `./dew test --lockfile path/to/dew.lock` | Any | Resolves locked foreign packages |

Test code can branch on the active runner with `#feature(runtime == "native")`, `#feature(runtime == "wasmtime")`, or `#feature(runtime == "slipstream")`.

---

## 2. Benchmarking (`dew bench`), Formatting (`dew fmt`) & Editor Tooling

### First-class benchmarks (`bench` & `black_box`)

Declare top-level microbenchmarks with `bench "name" { ... }` and wrap inputs or results in `black_box(expr)` to prevent constant folding and dead-code elimination:

```dew
fn hash_u32(x: U32) -> U32 {
    var h = x
    h = (h ^ (h >> 16)) * 73244475u32
    h = (h ^ (h >> 16)) * 73244475u32
    h ^ (h >> 16)
}

bench "hash u32" {
    hash_u32(black_box(123456789u32))
}
```

Run benchmarks with statistical summaries, Mann-Whitney U significance tests, and JSON baselines:

```sh
./dew bench                                  # Discover & run benchmarks (src/, benches/, tests/)
./dew bench -k hash benches/hash.dew         # Filter by substring
./dew bench --list benches/hash.dew          # List discovered benchmarks without running
./dew bench --save baseline.json             # Record raw samples as JSON (dew-bench-v1)
./dew bench --compare baseline.json          # Compare against a saved baseline (95% bootstrap CI)
./dew bench --target=wasm32-wasi             # Run benchmarks under Wasmtime
./dew bench --target=riscv64                 # Cross-run on RV64 (native or QEMU)
```

Normal builds and `--test` builds skip `bench` blocks completely.

### Streaming formatter (`dew fmt`)

Format Dew source files with the zero-AST, zero-libc streaming formatter (`tooling/fmt/dew_fmt.dew`):

```sh
./dew fmt src/main.dew                       # Format in place (lazy copy-on-first-diff)
./dew fmt --check src/main.dew               # Exit non-zero if formatting differs (CI)
./dew fmt --stdout --indent 2 src/main.dew   # Write formatted output to stdout
```

*(Build the native formatter binary in a checkout with `just dewfmt`; otherwise `dew fmt` falls back to the Wasm-JS formatter under Node.js.)*

### VS Code extension, LSP & Source Debugging

[`editors/vscode/`](../../editors/vscode/) provides Dew TextMate syntax highlighting (including Markdown ` ```dew ` fences), snippets, a Wasm-backed LSP language service (`tooling/analysis/`, built via `just language-service`), formatting, and integrated DAP debugging exclusively via the 100% self-hosted zero-libc debugger **[`dewbug`](../debugging-guide.md)** (`just dewbug`; internals in [Debugging Architecture](../debugging-architecture.md)).

---

## 3. Targets, OS Profiles & Support Matrix

Select output targets with `--target=TARGET` and override the OS seen by `#feature(os == ...)` with `--os=OS`.

### Valid `--target` and `--os` combinations

| `--target` value | Output Format | Default `--os` | Other Allowed `--os` |
| --- | --- | --- | --- |
| `x86_64`, `x86_64-fp16` | Relocatable ELF64 object (x86-64-v3 AVX2/FMA/BMI by default; scalar-only under `--no-simd` / `--profile=kernel`) | Host OS (`linux`, `macos`, `windows`) | `linux`, `macos`, `windows`, `unknown`, `none` |
| `aarch64`, `aarch64-fp16` | Relocatable ELF64 object (128-bit NEON auto-vectorization) | Host OS | `linux`, `macos`, `windows`, `unknown`, `none` |
| `riscv64`, `riscv64-fp16` | Relocatable ELF64 object (scalar RV64GC + Zba/Zbb default; `--no-zba`/`--no-zbb` opt-out; `--rvv` enables VLEN-agnostic RVV 1.0 auto-vectorization) | Host OS | `linux`, `macos`, `windows`, `unknown`, `none` |
| `wasm32-wasi`, `wasm32-wasi-fp16` | Multi-memory core Wasm module | `wasi` | *(only `wasi`)* |
| `wasm32-unknown`, `wasm32-unknown-fp16` | Multi-memory core Wasm module | `unknown` | `facet` |
| `wasm32-js` (`wasm-js`), `wasm32-js-fp16` *(self-hosted)* | Multi-memory Wasm + `DEWJS01` ESM metadata | `js` | *(only `js`)* |

> **Defaults:** A native self-hosted compiler defaults `--target` to its own host architecture (`x86_64`, `aarch64`, or `riscv64`). The WASI-hosted compiler defaults to `wasm32-wasi`.

### Platform Capabilities Matrix

| Platform | Linking Model | Runtime Characteristics |
| --- | --- | --- |
| **Linux x86-64 / AArch64 / RV64** | Static ELF, **zero libc** (`dewlink` / `lld -flavor gnu -static`; on-demand runtime linking, executable DCE, auto-links OpenSSL only if `stdlib/tls.dew` is used; bare-metal `--os none --text-base` supported for S-mode/OpenSBI kernels) | Full checked runtime, parallel scoped tasks, streams/sync FS, IPv4/IPv6 TCP+UDP, DNS, HTTP/TLS, AVX2 / 128-bit NEON / RV64 Zba+Zbb & opt-in `--rvv` RVV 1.0 auto-vectorization, self-hosted compiler host |
| **macOS x86-64 / AArch64** | ELF translated to Mach-O, links `libSystem` | Full native checked runtime & stdlib parity (streams, sync FS, clocks, args/env, processes, IPv4/IPv6 TCP+UDP/DNS), `MAP_JIT` code publication, parallel scoped tasks (pthreads), self-hosted compiler host *(host TLS remains Linux-only; desktop archives ship 100% compiled native `dewdrop`, `dew`, `dewlink`, `dewfmt`, `dewbug`, `dewtest`, `dewbench`, `dewdis`)* |
| **Windows x86-64 / AArch64** | ELF translated to COFF, imports `kernel32` (and `ws2_32.dll` on demand when networking is used) | Full native checked runtime & stdlib parity (streams, sync FS, clocks, args/env, processes, IPv4/IPv6 TCP+UDP/DNS via Winsock2 thunks), parallel scoped tasks (Win32), SysV-to-Win64 thunks; x86-64 supports compiler host *(host TLS remains Linux-only)* |
| **Wasm WASI Preview 1** | Core Wasm merged with checked runtime + `wasi.wat` | Multi-memory command (`_start` + `memory`), files (preopen), clocks, serial tasks, WASI self-hosted compiler |
| **Wasm WASI 0.2 (pure `--wasi2`)** | Adapter-free WASI 0.2 component (`link_wasm.py --wasi2`) | Native WASI 0.2 FS, streams, clocks, and IPv4/IPv6 TCP + UDP with zero Preview 1 adapter |
| **Wasm WASI 0.2 Sockets (legacy)** | Component wrapped via `wasm-tools` + `--wasi-sockets-adapter` | Preview 1 command + WASI 0.2 IPv4 TCP (`net.dew`, `http.dew`) |
| **Wasm Facet 0.1** | Core Wasm merged with checked runtime + `facet.wat` | Exact `std:facet` host imports, multi-result host adapter |
| **Wasm JS / TypeScript (`wasm-js`)** | `dew build --target=wasm-js` (`scripts/link_wasm_js.py`) | Reusable `.wasm` + ESM `.mjs` + `.d.ts` with bidirectional JS object/string/array hoisting & static ESM `extern` linking |

---

## 4. Linking Executables, WebAssembly Commands & ESM Bundles

The compiler always emits an unlinked object (`.o`) or core module (`.wasm`). Dewdrop's self-hosted `dewlink` (`dew link` / `dew build`, plus the reference linkers in `scripts/`) automatically compiles, caches, and links only the required checked runtime groups on demand, applying executable dead-function elimination (DCE) to keep binaries compact:

### Native linking (`dew build` and `dewlink`)

```sh
# Single-command native build (defaults to the host architecture; static zero-libc on Linux)
./dew build -o build/app app.dew

# Or compile and link in two explicit steps
./dew --target=x86_64 app.dew > build/app.o
build/dewlink build/app.o -o build/app --os linux --target x86_64 --compiler build/dewdrop-dew

# Cross-link for macOS ARM64 (with an SDK) or Windows x86-64
./dew --target=aarch64 --os=macos app.dew > build/app-arm.o
build/dewlink build/app-arm.o -o build/app-mac --os macos --target aarch64 --macos-sdk /path/to/MacOSX.sdk

./dew --target=x86_64 --os=windows app.dew > build/app-win.o
build/dewlink build/app-win.o -o build/app.exe --os windows --target x86_64
```

Useful native linking flags (accepted by `dewlink`, `dew build`, and `dew test` on native targets):
- `--link-provider NAMESPACE FILE` — bind an `extern "NAMESPACE"` block directly to a local `.o`, `.a`, or shared library (`.so`/`.dylib`) without creating a `dew.lock` entry (verifies symbol ownership via `llvm-nm`).
- `--allow-extern NAMESPACE` — allow symbols in an `extern "NAMESPACE"` block to resolve from system or `-l` libraries.
- `--link-object path/to/extra.o` — link extra C/Zig/Rust/assembly objects or `.a` archives for unnamespaced (`dh_*`) or transitive foreign symbols.
- `--libc` / `--host-libc` — on Linux, link against the host C runtime (`libc` + CRT startup + TLS + static constructors) so C, Zig (`-lc`), and Rust `std` libraries work cleanly without pulling in OpenSSL. (Automatically enabled when linking a Linux `.so` shared library, `--host-tls`, or a locked package declaring `"native": { "libc": true }`.)
- `-L DIR` / `--link-dir DIR` and `-l LIB` / `--link-lib LIB` — add library search directories and link system/external libraries (e.g., `-lm`, `-lpthread`, `-lgcc_s`, `-ldl`).
- `--link-arg ARG` — pass an extra raw flag to the native linker (e.g., `--link-arg=-Wl,--gc-sections` or `--link-arg=-Wl,-rpath,$ORIGIN`).
- `--lockfile path/to/dew.lock` — supply an explicit package lockfile.
- `--host-tls` — explicitly link the Linux host OpenSSL provider (auto-enabled when `ds_tls_*` symbols are referenced).
- `--compiler build/dewdrop-dew` (or `--runtime-dew`) *(for `dewlink`)* — specify the self-hosted compiler binary used to compile runtime objects.
- `--text-base ADDR` / `--image-base ADDR` and `--stack-size BYTES` *(with `--os none`)* — link bare-metal ELF64 kernel images at a 4 KiB-aligned load address (such as `0x80200000` with [`boot/rv64_sbi_entry.S`](../../boot/README.md)), placing `.text.boot` at `ADDR` and synthesizing `__bss_start`/`__bss_end`/`__stack_top`.
- `--strip` — strip symbols/section metadata from linked native executables.
- `--compiler-host` / `--debugger-host` *(for `dewlink`)* — link the compiler-driver I/O layer or `dewbug` OS debugger host adapter.
- `dew self-host PLATFORM OUTPUT` — cross-build the self-hosted compiler for `linux-{x86_64,aarch64,riscv64}`, `macos-{aarch64,x86_64}`, or `windows-x86_64`.

### WebAssembly linking (`dew build` / `dewlink`)

```sh
# WASI Preview 1 command (one-step build)
dew build --target=wasm32-wasi -o build/app-wasi.wasm app.dew
wasmtime run -W multi-memory=y build/app-wasi.wasm

# Pure adapter-free WASI 0.2 component (FS, streams, clocks, IPv4/IPv6 TCP & UDP)
dew build --target=wasm32-wasip2 -o build/app-wasi2.wasm app.dew
wasmtime run -W multi-memory=y --dir=. -S inherit-network=y -S allow-ip-name-lookup=y build/app-wasi2.wasm

# Explicit two-step linking with dewlink (or reference script scripts/link_wasm.py)
dew --target=wasm32-wasi app.dew > build/app.wasm
dewlink --target wasm32-wasi build/app.wasm -o build/app-wasi.wasm

# Facet 0.1 command (auto-detected if importing std:facet, or pass --facet)
dew --target=wasm32-unknown --os=facet app.dew > build/app-facet.wasm
dewlink --target wasm32-unknown --os facet build/app-facet.wasm -o build/app-facet-cmd.wasm

# Legacy WASI 0.2 sockets component (for stdlib/net.dew and stdlib/http.dew)
python3 scripts/link_wasm.py build/app.wasm build/app-net.wasm \
  --wasi-sockets-adapter path/to/wasi_snapshot_preview1.command.wasm
```

### JavaScript / TypeScript ESM bundling (`dew build --target=wasm-js`)

```sh
./dew build --target=wasm-js -o dist/app app.dew
# Emits dist/app.wasm, dist/app.mjs, and dist/app.d.ts
```

Use `--esm-import NAMESPACE[=SPECIFIER]` to bind `extern "NAMESPACE"` blocks to static JS ESM imports, and `--no-top-level-await` to export an explicit `instantiate()` helper instead of top-level `await`.

Useful `link_wasm.py` flags:
- `--link-module NAMESPACE path/to/provider.wasm` — link a local Wasm module to satisfy an `extern "NAMESPACE"` block.
- `--lockfile path/to/dew.lock` — resolve locked Wasm packages.
- `--allow-import MODULE` — permit an additional unresolved host import in the final command.
- `--debug-dwarf` — rebuild source DWARF for the linked WASI command.

### Entry point selection

When linked as a command (native or Wasm), the runtime looks for entry points in this order:
1. `pub fn run(arg: U32) -> U32` (if present)
2. `pub fn main() -> <integer>` (zero parameters)

Before exiting, the runtime verifies that all scratch slots, recursion frames, callback permits, and task records were cleanly balanced, exiting with status `70` on any trap.

---

## 5. Polyglot Frontends (Rust, Zig, C99, Lean 4, K1) & Formal Verification (`--prove`)

- **Native Rust frontend (`*.rs`, `--cargo`):** Compiles `.rs` files and Cargo workspaces direct-to-SSA with a Layer-20 SSA-tape NLL borrow checker (`borrow_check.dew`), `FeCtVm`-interpreted `build.rs` and `proc-macro` crates, zero-AST `macro_rules!`, and 6-language `#repr(rust)` interop—compiling and testing the top 500 Rust libraries cleanly (`just check-rust`; see [Rust Frontend](../rust.md)).
- **Native Zig 0.17.1 frontend (`*.zig`, `--zig-lib-dir`):** Compiles `.zig` files direct-to-SSA with `FeCtVm` `comptime`, isolated per-allocator stacks (`stdlib/zig_rt.dew`), `@import`/`@embedFile`/`.zon`, and `#repr(zig)`—passing 115/115 upstream Zig 0.17.1 behavior tests, 16/16 Zig benchmark suites, and compiling and testing the top 500 Zig libraries (`just check-zig`; see [Zig Frontend](../zig.md)).
- **Native C99 frontend (`dew cc`):** Compiles C99 source files (and mixed `.c` + `.dew`/`.rs`/`.zig`/`.k1`/`.lean` programs) directly into DewIR using the streaming preprocessor (`tooling/common/c_pp.dew`), 27 bundled headers (`stdlib/libc/include/`), 11 demand-resolved pure-Dew `libc_*` modules, and CBMC-style `--prove-c-ub` verification (`just check-c`; see [C99 Frontend](../c99.md)).
- **Native Lean 4 (`dew lean` / `dew lake`) & K1 (`*.k1`) frontends:** Full 15-wave native Lean 4 compatibility (CIC kernel, elaborator, tabled SLG typeclasses, tactics, `MetaM`/`Qq`, `.olean`/Lake, 45 `stdlib/lean/` modules, 60-proof corpus; `just check-lean`; see [Lean 4 Frontend](../lean.md)) and zero-AST K1 passing 84/84 `suite1` + 20/20 stdlib (`just check-k1`; see [K1 Frontend](../k1.md)).
- **Formal verification (`--prove` / `--prove-strict`):** Run standalone `dew prove [--prove-strict]` (zero codegen) or pass `--prove` / `--prove-strict` to `dew check`, `dew build`, `dew compile`, `dew cc`, `dew lean`, or `dew test` to execute first-class contracts through the trusted linear `K_CORE` proof-tape kernel and promote strictly `K_CORE`-certified facts into the optimizer. All **426/426 `.dew` files** in Dewdrop self-verify under `--prove-strict` with zero `assume`s (see [Formal Verification Specification](../formal-verification.md)).

---

## 6. Foreign Functions (`extern`)

Use `extern` to call native C/assembly symbols, WebAssembly host functions, or installed foreign packages.

### Grouped `extern` blocks (preferred)

```dew
extern "services-é/v1" {
    fn notify(value: U32) -> Unit = "observe"
    fn increment(value: U32) -> U32 = "math.increment"
}

pub fn main() -> U32 {
    notify(2)
    increment(40)
}
```

How namespaces map per target:
- **Standard Wasm aliases:**
  - `extern "std:wasi"` → Wasm import module `"wasi_snapshot_preview1"`
  - `extern "std:facet"` → Wasm import module `"facet"`
- **Other namespaces on Wasm:** emitted verbatim as the Wasm import module name and field name.
- **Native targets:** the quoted right-hand string is the exact undefined linker symbol, and the block's namespace string is recorded in the `.dew.extern` ELF section so the linker verifies its provider.

### Calling WASI directly

```dew
extern "std:wasi" {
    fn yield_now() -> U32 = "sched_yield"
    fn exit_app(status: U32) -> Unit = "proc_exit"
}

pub fn main() -> U32 {
    yield_now()
    exit_app(42)
    0
}
```

### Single-declaration `extern fn`

```dew
// Explicit module.field binding
extern fn custom_add(a: U32, b: U32) -> U32 = "my_lib"."add_u32"

// Compatibility binding: Wasm imports `host.ping`, native links `dh_ping`
extern fn ping(code: U32) -> U32
```

### Foreign ABI rules

- **Up to 32 scalar parameters** (standard ABI stack spillover past 6 int / 8 FP on SysV x86-64 or 8 int / 8 FP on AAPCS64 and RV64) and either a scalar result or `Unit` (void ABI / zero-result Wasm type).
- **No dynamic aggregates, `String`, SIMD vectors, or `&...`** at native/core-Wasm foreign or `export fn` boundaries (only the runtime's internal `extern "rt"` `ds_*` helpers can take checked array references; `wasm32-js` additionally hoists strings, structs, enums, and arrays across the JS ESM boundary). Keep foreign objects on the foreign side behind opaque `U64`/`U32` handles.
- **Runtime gates:** Every non-freestanding foreign call is automatically bracketed with `dd_enter`/`dd_leave` runtime gates.
- **No unwinding through Dew frames:** Dew's normal return path reclaims scratch slots and updates recursion/foreign-call depth. Never let a Rust panic or C++ exception unwind across a Dew boundary—catch it inside the foreign `extern "C"` wrapper (e.g., `std::panic::catch_unwind`) and return a scalar status/sentinel value.
- **Windows x86-64 ABI note:** Dew's internal x86-64 calling convention stays System V even on Windows. Annotate Windows x86-64 foreign entry points with `__attribute__((sysv_abi))` in C/Clang, `callconv(.sysv)` in Zig, or `extern "sysv64"` in Rust (or use a small ABI shim as `runtime/foundation/windows_abi.S` does for Win32 APIs).

### Linking C, Zig, and Rust libraries

Dew's freestanding runtime (`runtime/foundation/native_memory.dew`) exports `memcpy`, `memmove`, `memset`, `memcmp`, and `bcmp`, so freestanding C, Zig (without `-lc`), and Rust `#![no_std]` (`-C panic=abort`) libraries link into 100% static, zero-libc Linux executables by default. When a library needs `libc`, heap allocation, thread-local storage, `libm`, or Rust `std` (`std::panic::catch_unwind`), pass `--libc` and the required `-l` libraries:

```sh
# 1. Freestanding C / Zig / Rust no_std (stays 100% static, zero-libc on Linux)
clang -std=c11 -O2 -ffreestanding -fno-stack-protector -c mylib.c -o mylib.o
./dew build -o build/app --link-provider mylib mylib.o app.dew

zig build-lib -static -OReleaseSmall -femit-bin=libzig.a mylib.zig
./dew build -o build/app --link-provider ziglib libzig.a app.dew

rustc --crate-type=staticlib -O -C panic=abort -o librust_nostd.a mylib.rs
./dew build -o build/app --link-provider rustlib librust_nostd.a app.dew

# 2. C with libc + libm (or direct system externs with --allow-extern)
clang -std=c11 -O2 -c helper.c -o helper.o && llvm-ar rcs libhelper.a helper.o
./dew build -o build/app --link-provider helper libhelper.a --allow-extern sysm --libc -lm app.dew

# 3. Zig with libc (std.heap.c_allocator)
zig build-lib -static -lc -OReleaseSmall -femit-bin=libzigc.a mylib.zig
./dew build -o build/app --link-provider zigc libzigc.a --libc app.dew

# 4. Rust std staticlib (Vec, thread_local!, std::panic::catch_unwind)
rustc --crate-type=staticlib -O -o librust.a mylib.rs
./dew build -o build/app --link-provider rustlib librust.a \
  --libc -lgcc_s -lpthread -lm -ldl --link-arg=-Wl,--gc-sections app.dew

# 5. Run first-class `dew test` against a native library
./dew test --link-provider rustlib librust.a --libc -lgcc_s -lpthread -lm -ldl tests/ffi.dew
```

Run `just check-native-ffi` to execute the repository's end-to-end C, Zig, and Rust native linking test suite.

---

## 6. Linking External Packages with `dew.lock`

Both `dewlink` and `link_wasm.py` automatically discover the nearest `dew.lock` (v1 JSON) walking up from the working directory (stopping at `dew.json`), or accept `--lockfile PATH`.

When your code writes:

```dew
extern "@example/math" {
    fn fast_mul(a: U32, b: U32) -> U32 = "example_fast_mul"
}
```

1. The linker finds `"@example/math"` in `dew.lock`, reads its local `path` and `dew.json` (checking name & version), and selects the target artifact inside that package:
   - **Native:** `lib/<platform>.a` (or `lib/<platform>.o`) — verified with `llvm-nm` to ensure the package defines every requested symbol uniquely with no shadowing.
   - **Wasm:** `lib/wasm32.wasm` — merged into the final command (resolving transitive locked dependencies too).
2. A native package's `dew.json` may optionally declare `"native"` link requirements so consumers do not have to pass `--libc` or `-l` flags manually:
   ```json
   {
     "name": "@example/rustmath",
     "version": "1.0.0",
     "native": {
       "platforms": {
         "linux-x86_64": {
           "libc": true,
           "libs": ["gcc_s", "pthread", "m", "dl"]
         }
       }
     }
   }
   ```
   Top-level `"libc"` and `"libs"` fields inside `"native"` apply to all native platforms and can be extended or overridden per platform under `"platforms"`. Application manifests can also declare `"stdlib": ["io", "flags", ...]` to pin standard library modules explicitly alongside automatic symbol-based resolution.
3. Unmatched namespaces become host imports on Wasm, or an unresolved-namespace error on native (unless bound via `--link-provider` or permitted via `--allow-extern`).

**Next:** [Scoped Concurrency & SIMD Programming →](07-concurrency-and-simd.md)
