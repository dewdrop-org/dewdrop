# Getting Started with Dewdrop

This guide walks you through building the self-hosted Dew compiler, writing and running your first native and WebAssembly programs, organizing multi-file projects, and running built-in tests.

---

## 1. Prerequisites & Building the Compiler

### Using `mise` (recommended)

The repository pins its toolchain in [`.mise.toml`](../../.mise.toml). If you have [`mise`](https://mise.jdx.dev/) installed:

```sh
mise trust
mise install
```

### Manual setup

To build and link programs from source, you need:
- **Goose v2026.4**, a C compiler (`gcc` or `clang`), `bash`, and [`just`](https://github.com/casey/just) (to build the bootstrap compiler)
- **Python 3.11+**, **Clang**, and **LLD** (to link native executables and compile runtime assembly)
- **WABT** (`wat2wasm`, `wasm-validate`), **Binaryen 133** (`wasm-merge`, `wasm-opt`), and **Wasmtime** (to link and run WebAssembly/WASI commands)

### Build the self-hosted compiler

From the repository root, run:

```sh
just self-host
```

This builds two compiler binaries:
1. `build/dewdrop` — the **Goose bootstrap compiler** (written in `compiler/*.goose`), used to compile the first stage.
2. `build/dewdrop-dew` — the **self-hosted Dew compiler** (written in `self_host/*.dew`), linked as a standalone native executable.

> **Tip:** Add the repository root to your `PATH` (or invoke `./dew`) so you can run the `dew` CLI directly. Release archives ship the `dew` wrapper alongside the compiled `dewdrop` binary.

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
python3 scripts/link_native.py linux-x86_64 build/hello.o build/hello
./build/hello
echo $?   # prints 42
```

Notice what `link_native.py` produced on Linux: a **static, libc-free executable** backed by Dew's own checked runtime (which is itself compiled from freestanding Dew).

For other native hosts, replace `linux-x86_64` with `linux-aarch64`, `macos-aarch64`, `macos-x86_64`, or `windows-x86_64`, and pass `-Dtarget=aarch64` if cross-compiling from x86-64.

### Compile and run as WebAssembly (WASI)

Compile the exact same source file to WASI Preview 1 and link it into a runnable command:

```sh
./dew -Dtarget=wasm32-wasi hello.dew > build/hello.wasm
python3 scripts/link_wasm.py build/hello.wasm build/hello-wasi.wasm
wasmtime run -W multi-memory=y build/hello-wasi.wasm
echo $?   # prints 42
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

Compile it by passing the needed standard library files alongside your source:

```sh
./dew greet.dew stdlib/files.dew stdlib/bytes.dew > build/greet.o
python3 scripts/link_native.py linux-x86_64 build/greet.o build/greet
./build/greet
cat greeting.txt
```

To run the same program under WASI, preopen the current directory with `--dir=.`:

```sh
./dew -Dtarget=wasm32-wasi greet.dew stdlib/files.dew stdlib/bytes.dew > build/greet.wasm
python3 scripts/link_wasm.py build/greet.wasm build/greet-wasi.wasm
wasmtime run -W multi-memory=y --dir=. build/greet-wasi.wasm
```

---

## 4. Multi-File Programs (Package Scope)

Dew does **not** use `import` statements (`import` is reserved). Instead, a Dew package is the set of `.dew` files you pass together to the compiler:

```sh
./dew main.dew math.dew stdlib/numbers.dew > build/app.o
```

How multi-file compilation works:
- All top-level declarations across all supplied files share **one flat package scope**.
- **Declaration order does not matter**—functions and types in `main.dew` can freely call private or public functions declared in `math.dew`, and vice versa.
- Top-level names must be unique across the joined files.
- Calls to external native libraries, Wasm host imports, or locked packages use [`extern` blocks](06-testing-targets-and-ffi.md#4-foreign-functions-extern).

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
- **Run tests in WebAssembly:** `./dew test -Dtarget=wasm32-wasi clamp.dew` (uses Wasmtime by default, or pass `-Druntime=slipstream` for Slipstream).
- **Direct compiler invocation:** On Linux and macOS, `build/dewdrop-dew test ...` also invokes the test runner directly.
- **How failures work:** `assert(false)`—or any runtime trap such as division by zero or out-of-bounds indexing—terminates that test process with exit code `70`. Each test runs in its own fresh process, so one failing test never poisons the rest of the suite.
- **Zero cost in normal builds:** Regular builds recognize `test "..." { ... }` blocks and skip their bodies completely.

---

## 6. Two Compilers: Self-Hosted vs. Bootstrap

While exploring the repository, you will see two binaries in `build/`:

| Binary | Source | Primary Role | CLI Style |
| --- | --- | --- | --- |
| `build/dewdrop-dew` (via `./dew`) | `self_host/*.dew` | **Primary Dew compiler.** Supports multi-file inputs, `spawn`/`join`, `test` / `--test`, stdin, x86-64, AArch64, and Wasm. | `./dew [OPTIONS] [SOURCE ...] > output` |
| `build/dewdrop` | `compiler/*.goose` | **Goose bootstrap compiler.** Used to bootstrap stage 1, emit `riscv64`, run `--check`, and compile legacy Stage-0 / `impl` fixtures. | `build/dewdrop [OPTIONS] SOURCE OUTPUT` |

As a Dew user, **prefer `./dew` (`build/dewdrop-dew`)** for everyday development. See [Freestanding Dew & Compiler Internals](08-freestanding-and-internals.md#6-bootstrap-vs-self-hosted-compiler) for the exact feature comparison between the two front ends.

---

## 7. Quick CLI Reference

```sh
# Compile one or more files to a native object (defaults to host architecture)
./dew main.dew helper.dew > app.o

# Compile from a seekable file on stdin (native compiler only)
./dew < main.dew > app.o

# Select an explicit target
./dew -Dtarget=x86_64 main.dew > app.o
./dew -Dtarget=aarch64 main.dew > app.o
./dew -Dtarget=wasm32-wasi main.dew > app.wasm
./dew -Dtarget=wasm32-unknown main.dew > app.wasm

# Enable FP16 SIMD profiles (append -fp16)
./dew -Dtarget=x86_64-fp16 main.dew > app.o

# Pass custom feature flags or override OS
./dew -Dtarget=aarch64 -Dos=macos -Dmode=fast main.dew > app.o

# Run tests natively or under WASI
./dew test
./dew test -Dtarget=wasm32-wasi app.dew stdlib/bytes.dew
```

**Next:** [A Tour of Dew →](02-language-tour.md)
