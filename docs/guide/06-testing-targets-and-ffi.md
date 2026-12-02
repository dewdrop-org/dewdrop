# Testing, Targets, Linking & Foreign Functions

This guide covers everything you need to test, cross-compile, link, and integrate Dew programs with C libraries, WebAssembly hosts, and locked packages.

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

### How `dew test` discovers and executes tests

1. **Automatic project discovery:** If you pass no file paths, `dew test` walks upward from the current directory to the nearest `dew.json` (falling back to the current directory). It collects:
   - `src/**/*.dew` (or `<root>/*.dew` if there is no `src/` directory), **plus**
   - `tests/**/*.dew`, sorted deterministically.
2. **Explicit file lists:** Pass files directly when you want full control (including stdlib files):
   ```sh
   ./dew test app.dew stdlib/numbers.dew stdlib/bytes.dew
   ```
3. **Compilation & isolation:** The runner invokes `<compiler> --test` once to compile all active tests into exported test entries (suppressing `main`/`run`), then links and executes each test in its own fresh process in source order. Returning normally passes; trapping (including `assert(false)`) fails that test and continues running the remaining tests.

### Selecting test targets and runtimes

| Command | Target | Runner |
| --- | --- | --- |
| `./dew test` | Host native (`x86_64` or `aarch64`) | Native executable |
| `./dew test -Dtarget=wasm32-wasi` | `wasm32-wasi` (`wasm-wasi` alias accepted) | `wasmtime` |
| `./dew test -Druntime=wasmtime` | Automatically selects `wasm32-wasi` | `wasmtime` |
| `./dew test -Druntime=slipstream` | Automatically selects `wasm32-wasi` | `slip` (or `$DEW_SLIPSTREAM`) |
| `./dew test --lockfile path/to/dew.lock` | Any | Resolves locked foreign packages |

Test code can branch on the active runner with `#feature(runtime == "native")`, `#feature(runtime == "wasmtime")`, or `#feature(runtime == "slipstream")`.

---

## 2. Targets, OS Profiles & Support Matrix

Select output targets with `-Dtarget=TARGET` and override the OS seen by `#feature(os == ...)` with `-Dos=OS`.

### Valid `-Dtarget` and `-Dos` combinations

| `-Dtarget` value | Output Format | Default `-Dos` | Other Allowed `-Dos` |
| --- | --- | --- | --- |
| `x86_64`, `x86_64-fp16` | Relocatable ELF64 object | Host OS (`linux`, `macos`, `windows`) | `linux`, `macos`, `windows`, `unknown` |
| `aarch64`, `aarch64-fp16` | Relocatable ELF64 object | Host OS | `linux`, `macos`, `windows`, `unknown` |
| `riscv64`, `riscv64-fp16` *(Goose bootstrap only)* | Relocatable ELF64 object | Host OS | `linux`, `unknown` |
| `wasm32-wasi`, `wasm32-wasi-fp16` | Multi-memory core Wasm module | `wasi` | *(only `wasi`)* |
| `wasm32-unknown`, `wasm32-unknown-fp16` | Multi-memory core Wasm module | `unknown` | `facet` |

> **Defaults:** A native self-hosted compiler defaults `-Dtarget` to its own host architecture (`x86_64` or `aarch64`). The WASI-hosted compiler defaults to `wasm32-wasi`.

### Platform Capabilities Matrix

| Platform | Linking Model | Runtime Characteristics |
| --- | --- | --- |
| **Linux x86-64 / AArch64** | Static ELF, **zero libc** (`lld -flavor gnu -static`) | Full checked runtime, parallel scoped tasks, files, clocks, TCP/DNS/HTTP, self-hosted compiler host |
| **Linux RV64** *(bootstrap)* | Static ELF, **zero libc** | Checked runtime (no self-hosted compiler host or scoped tasks yet) |
| **macOS x86-64 / AArch64** | ELF translated to Mach-O, links `libSystem` | Checked runtime, `MAP_JIT` code publication, parallel scoped tasks (pthreads), self-hosted compiler host |
| **Windows x86-64 / AArch64** | ELF translated to COFF, imports `kernel32` | Checked runtime, parallel scoped tasks (Win32), SysV-to-Win64 thunks; x86-64 supports compiler host |
| **Wasm WASI Preview 1** | Core Wasm merged with checked runtime + `wasi.wat` | Multi-memory command (`_start` + `memory`), files (preopen), clocks, serial tasks, WASI self-hosted compiler |
| **Wasm WASI 0.2 Sockets** | Component wrapped via `wasm-tools` + Preview 1 adapter | Adds IPv4 TCP (`net.dew`) and HTTP/1.1 (`http.dew`) |
| **Wasm Facet 0.1** | Core Wasm merged with checked runtime + `facet.wat` | Exact `std:facet` host imports, multi-result host adapter |

---

## 3. Linking Executables and WebAssembly Commands

The compiler always emits an unlinked object (`.o`) or core module (`.wasm`). Dewdrop includes two linkers in `scripts/` that automatically compile, cache, and link the checked Dew runtime for you:

### Native linking (`scripts/link_native.py`)

```sh
# Linux x86-64 (static, zero libc)
./dew -Dtarget=x86_64 app.dew > build/app.o
python3 scripts/link_native.py linux-x86_64 build/app.o build/app --runtime-dew build/dewdrop-dew

# Cross-link for macOS ARM64 (with an SDK) or Windows x86-64
./dew -Dtarget=aarch64 -Dos=macos app.dew > build/app-arm.o
python3 scripts/link_native.py macos-aarch64 build/app-arm.o build/app-mac --macos-sdk /path/to/MacOSX.sdk

./dew -Dtarget=x86_64 -Dos=windows app.dew > build/app-win.o
python3 scripts/link_native.py windows-x86_64 build/app-win.o build/app.exe
```

Useful `link_native.py` flags:
- `--runtime-dew build/dewdrop-dew` — compile the checked runtime with the self-hosted compiler (default uses `build/dewdrop`).
- `--link-object path/to/extra.o` — link extra C/assembly objects or `.a` archives for unnamespaced foreign symbols.
- `--lockfile path/to/dew.lock` — supply an explicit package lockfile.
- `--compiler-host` — link the compiler-driver I/O layer (used when building the compiler itself).

### WebAssembly linking (`scripts/link_wasm.py`)

```sh
# WASI Preview 1 command (default)
./dew -Dtarget=wasm32-wasi app.dew > build/app.wasm
python3 scripts/link_wasm.py build/app.wasm build/app-wasi.wasm
wasmtime run -W multi-memory=y build/app-wasi.wasm

# Facet 0.1 command (auto-detected if importing std:facet, or pass --facet)
./dew -Dtarget=wasm32-unknown -Dos=facet app.dew > build/app-facet.wasm
python3 scripts/link_wasm.py --facet build/app-facet.wasm build/app-facet-cmd.wasm

# WASI 0.2 sockets component (for stdlib/net.dew and stdlib/http.dew)
python3 scripts/link_wasm.py build/app.wasm build/app-net.wasm \
  --wasi-sockets-adapter path/to/wasi_snapshot_preview1.command.wasm
```

Useful `link_wasm.py` flags:
- `--link-module NAMESPACE path/to/provider.wasm` — link a local Wasm module to satisfy an `extern "NAMESPACE"` block.
- `--lockfile path/to/dew.lock` — resolve locked Wasm packages.
- `--allow-import MODULE` — permit an additional unresolved host import in the final command.

### Entry point selection

When linked as a command (native or Wasm), the runtime looks for entry points in this order:
1. `pub fn run(arg: U32) -> U32` (if present)
2. `pub fn main() -> <integer>` (zero parameters)

Before exiting, the runtime verifies that all scratch slots, recursion frames, callback permits, and task records were cleanly balanced, exiting with status `70` on any trap.

---

## 4. Foreign Functions (`extern`)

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

- **Maximum 6 scalar parameters** and either a scalar result or `Unit` (void ABI / zero-result Wasm type).
- **No dynamic aggregates, `String`, SIMD vectors, or `Ref<...>`** at foreign or `export fn` boundaries (only the runtime's internal `extern "rt"` `ds_*` helpers can take checked array references).
- **Runtime gates:** Every non-freestanding foreign call is automatically bracketed with `dd_enter`/`dd_leave` runtime gates.
- **Windows x86-64 ABI note:** Dew's internal x86-64 calling convention stays System V even on Windows, so calling Win32 DLL functions directly requires a small ABI shim (as `runtime/foundation/windows_abi.S` provides for the runtime itself).

---

## 5. Linking External Packages with `dew.lock`

Both `link_native.py` and `link_wasm.py` automatically discover the nearest `dew.lock` (v1 JSON) walking up from the working directory (stopping at `dew.json`), or accept `--lockfile PATH`.

When your code writes:

```dew
extern "@example/math" {
    fn fast_mul(a: U32, b: U32) -> U32 = "example_fast_mul"
}
```

1. The linker finds `"@example/math"` in `dew.lock`, reads its local `path` and `dew.json` (checking name & version), and selects the target artifact inside that package:
   - **Native:** `lib/<platform>.a` (or `lib/<platform>.o`) — verified with `llvm-nm` to ensure the package defines every requested symbol uniquely with no shadowing.
   - **Wasm:** `lib/wasm32.wasm` — merged into the final command (resolving transitive locked dependencies too).
2. Unmatched namespaces become host imports on Wasm, or an unresolved-namespace error on native.

**Next:** [Scoped Concurrency & SIMD Programming →](07-concurrency-and-simd.md)
