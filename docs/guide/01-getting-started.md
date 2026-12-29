# Getting Started with Dewdrop

> Looking for the ultra-short quickstart? See the top-level **[GETTING_STARTED.md](../../GETTING_STARTED.md)**.

This guide walks you through installing or building the self-hosted Dew compiler, writing and running your first native, WebAssembly, and JavaScript/TypeScript programs, organizing multi-file projects, formatting code, and running built-in tests and benchmarks.

---

## 1. Installing or Building the Compiler

### Quick install (macOS, Linux & Windows)

**macOS & Linux:**
```sh
curl -fsSL https://dewdrop.sh/install.sh | sh
```

**Windows (PowerShell):**
```powershell
irm https://dewdrop.sh/install.ps1 | iex
```

The installer detects your platform (`linux-x86_64`, `linux-aarch64`, `linux-riscv64`, `macos-aarch64`, `macos-x86_64`, `windows-x86_64`), verifies the compiler binary, and adds `dew` to your `PATH`. Pass `--from-source` (macOS/Linux) or `$env:DEW_FROM_SOURCE = "1"` (Windows) to build straight from GitHub source.

### Building from a git checkout (`mise` recommended)

The repository pins its toolchain in [`.mise.toml`](../../.mise.toml). If you have [`mise`](https://mise.jdx.dev/) installed:

```sh
mise trust
mise install
```

### Manual source prerequisites

To build and link programs from a checkout without `mise`, you need:
- A seed Dewdrop compiler (`just fetch-seed`, an existing `dewdrop`, or `DEW_SEED_COMPILER`), a C compiler (`gcc` or `clang`), `bash`, and [`just`](https://github.com/casey/just)
- **Clang** and **LLD** (for linking native executables and assembling minimal OS shims); everyday `dew` CLI commands (`dew`, `dewlink`, `dewtest`, `dewbench`, `dewfmt`, `dewbug`, `dewdis`) are 100% compiled Dew binaries—**Python 3.11+** is only needed for CI/verification scripts
- **WABT** (`wat2wasm`, `wasm-validate`), **Binaryen 134.a** (`wasm-merge`, `wasm-opt`), **`wasm-tools`**, and **Wasmtime 51.0.1** (to link and run WebAssembly/WASI/WASI 0.2 commands)

### Build the self-hosted compiler

From the repository root, run:

```sh
just self-host
```

This builds `build/dewdrop-dew` — the **self-hosted polyglot Dewdrop compiler** (140 files across `self_host/00_schema/`..`40_driver/`) — through a 3-stage fixed point (`seed -> stage1 -> stage2 -> stage3`, verifying byte-identical `stage2 == stage3`) and links it as a standalone native executable.

> **Tip:** Run `just tools` (or `just install`) so `build/dew` (or installed `dew`) is on your `PATH`. Release archives ship 100% compiled native Dew binaries (`dewdrop`, `dew`, `dewlink`, `dewfmt`, `dewbug`, `dewtest`, `dewbench`, `dewdis`; `.exe` on Windows).

---

## 2. Your First Dew Program

Create a file called `hello.dew`:

```dew
fn answer(left: U32, right: U32) -> U32 {
    left + right
}

pub fn main() -> U32 {
    answer(20, 22)
}
```

A few things to notice immediately:
- **No semicolons required:** Line breaks end declarations and statements (semicolons are optional).
- **Explicit return types:** Every function declares `-> Type` (use `Unit` or `()` when returning nothing).
- **Implicit return value:** The last expression in a block is its value.
- **Entry point:** `pub fn main()` takes no parameters. Its returned integer becomes the process exit code when linked as a standalone command.

### Compile and run natively (Linux x86-64)

The self-hosted compiler writes its compiled object (`.o`) or WebAssembly module (`.wasm`) to **stdout** and diagnostics to **stderr**:

```sh
./dew hello.dew > build/hello.o
build/dewlink build/hello.o -o build/hello --os linux --target x86_64
./build/hello
echo $?   # prints 42
```

Notice what `dewlink` produced on Linux: a **static, libc-free executable** backed by Dew's own checked runtime (which is itself compiled from freestanding Dew).

For other native hosts, replace `linux-x86_64` with `linux-aarch64`, `linux-riscv64`, `macos-aarch64`, `macos-x86_64`, or `windows-x86_64`, and pass `--target=aarch64` or `--target=riscv64` if cross-compiling from x86-64. Native macOS and Windows builds have full stdlib runtime parity for console I/O, files/FS, clocks, args/env, processes, and IPv4/IPv6 TCP/UDP networking (with `ws2_32.dll` linked on demand on Windows).

### Compile and run as WebAssembly (WASI or JavaScript ESM)

Compile the exact same source file to WASI Preview 1 and link it into a runnable command:

```sh
dew build --target=wasm32-wasi -o build/hello-wasi.wasm hello.dew
wasmtime run -W multi-memory=y build/hello-wasi.wasm
echo $?   # prints 42
```

*(Pass `--target=wasm32-wasip2` to emit a pure adapter-free WASI 0.2 component, or invoke `dewlink --target wasm32-wasi` directly on a pre-compiled `.wasm` object.)*

Or build a ready-to-import **JavaScript / TypeScript ESM bundle** (`.wasm` + `.mjs` + `.d.ts`) in one command:

```sh
./dew build --target=wasm-js -o build/hello-js hello.dew
```

> **Note:** Dew's WebAssembly output uses the Wasm multi-memory proposal (`-W multi-memory=y` in Wasmtime) to keep application memories, scratch storage, and runtime metadata isolated.

---

## 3. Writing a Program That Prints Output

Dew's core language stays intentionally minimal—file and console I/O live in the standard library or explicit `extern` host declarations. Here is a quick example using `stdlib/files.dew` and `stdlib/bytes.dew` (or on WASI/Linux, writing a file):

```dew
pub fn main() -> U32 {
    let message: Array<U8> = []
    bytes_append_string(&message, "Hello from Dew!\n")
    if write_file("greeting.txt", &message) { 0 } else { 1 }
}
```

Compile and run it directly—`dew` automatically resolves `stdlib/files.dew` and `stdlib/bytes.dew` (and any transitive stdlib dependencies) from the symbols your code calls:

```sh
./dew run greet.dew
cat greeting.txt
```

Or build a standalone static executable:

```sh
./dew build -o build/greet greet.dew
./build/greet
cat greeting.txt
```

To run the same program under WASI, preopen the current directory with `--dir=.`:

```sh
./dew build --target=wasm32-wasi -o build/greet-wasi.wasm greet.dew
wasmtime run -W multi-memory=y --dir=. build/greet-wasi.wasm
```

*(You can also list modules explicitly in `dew.json` under `"stdlib": ["files"]`, pass explicit `stdlib/*.dew` files to `dewdrop`, or opt out of automatic symbol-based resolution with `--no-auto-stdlib`.)*

---

## 4. Multi-File Programs (`dew.json` & Package Scope)

Dew does **not** use `import` statements (`import` is reserved). Instead, a Dew package is the set of `.dew` files in your project (auto-discovered from `src/**/*.dew` or `*.dew` next to `dew.json`, or passed explicitly on the CLI):

```sh
./dew build -o build/app main.dew math.dew
```

How multi-file compilation works:
- All top-level declarations across all supplied files share **one flat package scope**.
- **Declaration order does not matter**—functions and types in `main.dew` can freely call private or public functions declared in `math.dew`, and vice versa.
- **Automatic stdlib resolution:** `dew` scans your sources against `stdlib/manifest.json` and automatically adds any stdlib modules and transitive dependencies you reference (you can also pin modules in `dew.json` via `"stdlib": ["io", "json"]` or opt out with `--no-auto-stdlib`).
- Top-level names must be unique across the joined files; use `local` (`local fn`, `local const`, `local static`, `local struct`, `local enum`, `local type`) to keep file-private helpers isolated to a single source file without colliding across files, and per-type method names live in their own `Type::method` namespace without colliding.
- Calls to external native libraries, Wasm host imports, or locked packages use [`extern` blocks](06-testing-targets-and-ffi.md#5-foreign-functions-extern).

---

## 5. Writing and Running Tests with `dew test`

Dew has first-class `test` declarations built into the language:

```dew
fn clamp(value: I32, low: I32, high: I32) -> I32 {
    if value < low {
        low
    } else if value > high {
        high
    } else {
        value
    }
}

test "clamp keeps values in range" {
    assert(clamp(5, 0, 10) == 5)
    assert(clamp(-3, 0, 10) == 0)
    assert(clamp(99, 0, 10) == 10)
}
```

Run tests directly with `dew test`:

```sh
./dew test clamp.dew
```

Output:

```text
test 'clamp keeps values in range' ... ok
1 passed, 0 failed
```

Key testing workflows:
- **Zero-config project discovery:** Running `dew test` with no file arguments walks up to the nearest `dew.json` (or uses the current directory) and automatically loads `src/**/*.dew` (or `*.dew` if there is no `src/`) plus `tests/**/*.dew`.
- **Run tests in WebAssembly:** `./dew test --target=wasm32-wasi clamp.dew` (WASI Preview 1 via Wasmtime), `./dew test --target=wasm32-wasip2 clamp.dew` (adapter-free WASI 0.2), or `--runner=slipstream` for Slipstream.
- **Direct compiler invocation:** On Linux and macOS, `build/dewdrop-dew test ...` also invokes the test runner directly.
- **How failures work:** `assert(false)`—or any runtime trap such as division by zero or out-of-bounds indexing—terminates that test process with exit code `70`. Each test runs in its own fresh process, so one failing test never poisons the rest of the suite.
- **Zero cost in normal builds:** Regular builds recognize `test "..." { ... }` and `bench "..." { ... }` blocks and skip their bodies completely.

---

## 6. Formatting & Benchmarking (`dew fmt` & `dew bench`)

Dewdrop also ships a zero-AST streaming formatter and a statistical benchmark runner:

```sh
# Format files in place (or verify formatting in CI with --check)
./dew fmt hello.dew
./dew fmt --check src/

# Run top-level `bench "name" { ... }` blocks (use `black_box(x)` to prevent constant folding)
./dew bench hello.dew
./dew bench --save baseline.json hello.dew
./dew bench --compare baseline.json hello.dew
```

*(From a source checkout, build the native formatter binary once with `just dewfmt`; otherwise `dew fmt` falls back to the Wasm-JS formatter under Node.js.)*

---

## 7. Compiler & Tooling Binaries

From a source checkout, `just self-host` builds `build/dewdrop-dew` (140 files across `self_host/00_schema/`..`40_driver/`) and `just tools` builds the standalone CLI suite (`dew`, `dewlink`, `dewfmt`, `dewtest`, `dewbench`, `dewbug`, `dewdis`, and Linux `dewpkg`).

For everyday development, invoke everything through `dew` (or `build/dew` from a checkout):
- `dew build` / `dew run` / `dew compile` / `dew check` / `dew prove` — automatically resolve stdlib modules, auto-detect `.dew`, `.rs` (plus `--cargo Cargo.toml`), `.zig` (plus `--zig-lib-dir`), `.c`, `.lean` (plus `--lean-path`), and `.k1` inputs, discover `dew.json` projects, support `--prove` and `--prove-strict` formal verification, and apply on-demand runtime linking + executable dead-function elimination.
- `dew cc` — compile C99 translation units (and mixed `.c` + `.dew` programs) direct-to-SSA with the streaming preprocessor, 27 bundled headers, demand-resolved pure-Dew `libc_*` modules, and `--prove-c-ub` (see [docs/c99.md](../c99.md)).
- `dew lean` / `dew lake` — verify and compile native Lean 4 `.lean` files and Lake workspaces with `.olean`/`.dewolean` v2 caching (see [docs/lean.md](../lean.md)).
- `dew test` / `dew bench` / `dew fmt` / `dew debug` / `dew dump ir` / `dew self-host` — polyglot test runner (Dew, Rust `#[test]` / `--cargo`, Zig `test`, K1), benchmark runner, formatter, native `dewbug` debugger, SSA tape inspector, and cross-platform self-host builder commands.

See [Rust](../rust.md), [Zig](../zig.md), [C99](../c99.md), [Lean 4](../lean.md), [K1](../k1.md), and [Freestanding Dew & Compiler Internals](08-freestanding-and-internals.md) for frontend guides and the 3-stage self-hosting fixed point.

---

## 8. Quick CLI Reference

```sh
# Compile one or more files to a native object (defaults to host architecture)
./dew main.dew helper.dew > app.o

# Compile from a seekable file on stdin (native compiler only)
./dew < main.dew > app.o

# Select an explicit target
./dew --target=x86_64 main.dew > app.o
./dew --target=aarch64 main.dew > app.o
./dew --target=riscv64 main.dew > app.o            # scalar RV64GC + Zba/Zbb default
./dew --target=riscv64 --rvv main.dew > app.o # opt-in RVV 1.0 auto-vectorization
./dew --target=wasm32-wasi main.dew > app.wasm
./dew --target=wasm32-unknown main.dew > app.wasm

# Build a JavaScript / TypeScript ESM bundle (.wasm + .mjs + .d.ts)
./dew build --target=wasm-js -o dist/app main.dew

# Enable FP16 SIMD profiles (append -fp16)
./dew --target=x86_64-fp16 main.dew > app.o

# Pass custom #feature flags (-F), compile-time constants (-D), OS overrides, or profile capacity caps
./dew --target=aarch64 --os=macos -Fmode=fast main.dew > app.o
./dew build --profile=large -o build/app main.dew

# Formal verification (`--prove` / `--prove-strict`) and polyglot frontends
dew prove main.dew
dew prove --prove-strict main.dew
dew build --opt=release --prove -o build/app main.dew
dew run main.rs
dew test --cargo Cargo.toml
dew run main.zig
dew test main.zig
dew cc -O3 -o build/hello_c hello.c
dew lean --prove-strict proofs.lean
dew lake build ./my_lean_project
dew run app.k1

# Format, test, benchmark, debug, and inspect SSA IR
./dew fmt main.dew
./dew test
./dew test --target=wasm32-wasi app.dew
./dew test --target=wasm32-wasip2 app.dew
./dew bench
./dew debug
./dew dump ir main.dew
```

**Next:** [A Tour of Dew →](02-language-tour.md)
