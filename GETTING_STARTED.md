# Getting Started with Dewdrop

Get up and running with **Dew** and the self-hosted, polyglot **Dewdrop** compiler in two minutes.

---

## 1. Install

### macOS & Linux

```sh
curl -fsSL https://dewdrop.sh/install.sh | sh
```

### Windows (PowerShell)

```powershell
irm https://dewdrop.sh/install.ps1 | iex
```

The installer detects your OS and CPU architecture (`linux-x86_64`, `linux-aarch64`, `linux-riscv64`, `macos-aarch64`, `macos-x86_64`, `windows-x86_64`), verifies the compiler binary, and adds `dew` to your `PATH`.

<details>
<summary>Installer options & building from source</summary>

- **Install from source (macOS / Linux):**
  ```sh
  curl -fsSL https://dewdrop.sh/install.sh | sh -s -- --from-source
  ```
- **Pin a version or custom directory (macOS / Linux):**
  ```sh
  curl -fsSL https://dewdrop.sh/install.sh | sh -s -- --version v0.8.0 --dir "$HOME/.local/dewdrop"
  ```
- **Windows environment overrides:**
  ```powershell
  $env:DEW_INSTALL_DIR = "$env:LOCALAPPDATA\Dewdrop"
  $env:DEW_FROM_SOURCE = "1"   # optional: build from source
  irm https://dewdrop.sh/install.ps1 | iex
  ```
- **From a git checkout:**
  ```sh
  git clone https://github.com/jtenner/dewdrop.git
  cd dewdrop
  mise trust && mise install
  just self-host
  ```

</details>

Check that `dew` is ready:

```sh
dew --help
```

---

## 2. Write Your First Dew File

Save this as `hello.dew`:

```dew
fn answer(left: U32, right: U32) -> U32 {
    requires left <= 1000u32 && right <= 1000u32
    returns(sum => sum == left + right)
    left + right
}

pub fn main() -> U32 {
    returns(r => r == 42u32)
    answer(20, 22)
}

test "answer adds two numbers" {
    assert(answer(20, 22) == 42)
}

proof "answer equals 42" {
    prove answer(20u32, 22u32) == 42u32
}
```

---

## 3. Run Tests & Formal Proofs

```sh
dew test hello.dew
```

```text
test 'answer adds two numbers' ... ok
1 passed, 0 failed
```

Run the exact same tests in WebAssembly (Wasmtime):

```sh
dew test --target=wasm32-wasi hello.dew
```

Verify your formal contracts without emitting binaries (use `--prove-strict` to enforce 100% function coverage with zero `assume` statements):

```sh
dew prove --prove-strict hello.dew
```

---

## 4. Build for Native, WASI, or JavaScript/TypeScript

### Native executable (zero libc on Linux)

```sh
dew build -o hello hello.dew
./hello
echo $?   # 42
```

*(For two-step compilation, run `dew compile -o hello.o hello.dew && dew link hello.o -o hello`; use `-o hello.exe` on Windows.)*

### WebAssembly (WASI Preview 1 or WASI 0.2)

```sh
dew build --target=wasm32-wasi -o hello-wasi.wasm hello.dew
wasmtime run -W multi-memory=y hello-wasi.wasm
echo $?   # 42
```

Use `--target=wasm32-wasip2` for an adapter-free WASI 0.2 component.

### JavaScript / TypeScript ESM bundle (`wasm-js`)

```sh
dew build --target=wasm-js -o dist/hello hello.dew
```

This emits `dist/hello.wasm`, `dist/hello.mjs`, and `dist/hello.d.ts` ready to import from Node.js, Deno, Bun, or the browser.

---

## 5. Multi-Language Compilation (Rust, Zig, C99, Lean 4, K1)

Dewdrop lowers **Dew**, **Rust**, **Zig**, **C99**, **Lean 4**, and **K1** directly into the same SSA `InstructionTape`—so you can build, run, test, and even mix them in one zero-libc binary:

```sh
# Rust (with SSA-tape NLL borrow checking, Cargo workspaces, FeCtVm build.rs & proc-macros)
dew run main.rs
dew build --cargo Cargo.toml -o app src/main.rs
dew test --cargo Cargo.toml

# Zig 0.17.1 (with comptime generics, @import/@embedFile/.zon, isolated per-allocator stacks)
dew run main.zig
dew build --zig-lib-dir /path/to/zig/lib -o app main.zig
dew test main.zig

# C99 (streaming preprocessor, 27 bundled headers, 11 pure-Dew libc_* modules, --prove-c-ub)
dew cc -O3 -o hello_c hello.c
dew cc --prove-only --prove-c-ub util.c

# Lean 4 (native CIC kernel, tactics, MetaM/Qq, Lake workspaces & .olean caching)
dew lean --prove-strict proofs.lean
dew lake build ./my_lean_project

# K1 (direct-to-SSA with zero-libc Linux :posix-linux)
dew run app.k1
dew test app.k1

# Mix all 6 languages together via universal `#repr(rust)` ABI parity:
dew run main.dew lib.rs helper.c util.zig kern.k1 spec.lean
```

---

## 6. Console I/O and CLI Flags (`stdlib/io.dew`, `stdlib/flags.dew`)

Save this as `greet.dew`:

```dew
pub fn main() -> I32 {
    let cli = Flags::new("greet", "Read a name from stdin and greet it.");
    Flags::str_flag(&cli, "prefix", 'p', "Greeting prefix");
    Flags::bool_flag(&cli, "help", 'h', "Show usage");

    if !Flags::parse(&cli) {
        let err: Array<U8> = [];
        let _ = Flags::error(&cli, &err);
        let _ = write_err_ln_bytes(&err);
        return 2;
    }
    if Flags::has(&cli, "help") {
        let usage: Array<U8> = [];
        let _ = Flags::format_usage(&cli, &usage, "[OPTIONS]");
        let _ = write_bytes(&usage);
        return 0;
    }

    let prefix: Array<U8> = [];
    if !Flags::get(&cli, "prefix", &prefix) {
        let _ = bytes_append_string(&prefix, "Hello, ");
    }

    let _ = write("Name: ");
    let name: Array<U8> = [];
    match read_in(&name, 256u32) {
        Ok(Some(_)) => {
            let _ = write_bytes(&prefix);
            let _ = write_ln_bytes(&name);
            0
        }
        _ => {
            let _ = write_err_ln("greet: expected a line on stdin");
            1
        }
    }
}
```

Run it natively on Linux, macOS, or Windows (or with `--target=wasm32-wasi`)—`dew` automatically resolves the required standard library modules (`io`, `flags`, `args`, `bytes`, `types`) with no manual stdlib paths:

```sh
echo "Dew" | dew run greet.dew -- --prefix="Hi, "
```

*(You can also pin modules explicitly in `dew.json` via `"stdlib": ["io", "flags"]`, or disable automatic resolution with `--no-auto-stdlib`.)*

---

## 7. Everyday Tools Built Into `dew`

To install project dependencies on Linux, run `dewpkg install` in a directory
with a `dew.json` manifest. See the [package guide](docs/dewpkg.md) for a local,
offline example.

| Task | Command |
| --- | --- |
| **Build & run (cached)** | `dew run hello.dew` *(also accepts `.rs`, `.zig`, `.c`, `.lean`, `.k1`; pass `--` to forward args)* |
| **Build native / WASI / JS** | `dew build -o hello hello.dew` / `dew build --target=wasm-js -o dist/app app.dew` |
| **Compile Rust / Cargo** | `dew build --cargo Cargo.toml -o app src/main.rs` / `dew test --cargo Cargo.toml` *(see [docs/rust.md](docs/rust.md))* |
| **Compile Zig 0.17.1** | `dew build [--zig-lib-dir DIR] -o app main.zig` / `dew test main.zig` *(see [docs/zig.md](docs/zig.md))* |
| **Compile C99 (`dew cc`)** | `dew cc -O3 -o hello hello.c` *(direct-to-SSA C99 + streaming preprocessor + pure-Dew libc; see [docs/c99.md](docs/c99.md))* |
| **Verify/build Lean 4** | `dew lean --prove-strict proofs.lean` / `dew lake build DIR` *(see [docs/lean.md](docs/lean.md))* |
| **Compile K1** | `dew run app.k1` / `dew test app.k1` *(see [docs/k1.md](docs/k1.md))* |
| **Formal verification** | `dew prove --prove-strict hello.dew` / `dew build --prove -o hello hello.dew` *(see [docs/formal-verification.md](docs/formal-verification.md))* |
| **Type-check only** | `dew check hello.dew` *(works across `.dew`, `.rs`, `.zig`, `.c`, `.lean`, `.k1`)* |
| **Format code** | `dew fmt hello.dew` *(native compiled binary on Linux, macOS, and Windows; add `--check` for CI)* |
| **Run polyglot tests** | `dew test` *(auto-discovers Dew projects & Cargo crates; runs Dew, Rust `#[test]`, Zig `test`, and K1 tests)* |
| **Run benchmarks** | `dew bench` *(runs `bench "..." { ... }` blocks with `black_box`)* |
| **Debug natively** | `dew debug` *(launches the 100% self-hosted zero-libc `dewbug` DAP debugger)* |
| **Inspect SSA IR** | `dew dump ir hello.dew` *(add `--guards` or `--no-optimize`)* |
| **Compile object** | `dew compile -o app.o app.dew` *(auto-resolves stdlib; add `--no-auto-stdlib` to opt out)* |

Editor support (TextMate syntax highlighting, Wasm-backed LSP, Lean/Dew Proof Infoview, formatting, and integrated native debugging via `dewbug`) lives in [`editors/vscode/`](editors/vscode/).
Other standalone binaries shipped with the toolchain include `dewlink` (linker with bare-metal `--os none` support), `dewdis` (ELF/Wasm disassembler), and Linux `dewpkg` (`dew install`).

---

## Next Steps

- **[Full Getting Started & Project Workflow](docs/guide/01-getting-started.md)** — multi-file packages, writing files, and compiler options
- **[A Tour of Dew](docs/guide/02-language-tour.md)** — syntax, strict numeric typing, control flow, and `#feature` flags
- **[Standard Library Handbook](docs/guide/05-stdlib-handbook.md)** — all 90 stdlib modules (core Dew modules, streams, FS, TCP/UDP, TLS, JSON/YAML/TOML/CSV, crypto, compression, math, atomics/locks, HTTP, 11 pure-Dew C99 `libc_*`, plus Rust/Zig/K1/Lean/proof support modules)
- **[Rust Frontend & Cargo](docs/rust.md)** — zero-AST Rust, SSA-tape NLL borrow checking, Cargo/`build.rs`/proc-macros, and 6-language `#repr(rust)` interop
- **[Zig Frontend](docs/zig.md)** — zero-AST Zig 0.17.1, `comptime`, isolated per-allocator stacks, and `#repr(zig)`
- **[C99 Frontend (`dew cc`)](docs/c99.md)** — compiling C99 and mixed `.c` + `.dew` programs with pure-Dew libc & `--prove-c-ub`
- **[Lean 4 Frontend & Prover (`dew lean` / `dew lake`)](docs/lean.md)** — native CIC kernel, tactics, `MetaM`/`Qq`, `.olean` caching, and bidirectional Dew interop
- **[K1 Frontend](docs/k1.md)** — zero-AST K1 with `#repr(k1)` and zero-libc `:posix-linux`
- **[Formal Verification (`--prove`)](docs/formal-verification.md)** — first-class contracts, `K_CORE` proof-tape verification, and optimizer fact promotion
- **[Quick Reference & Cheat Sheet](docs/guide/09-cheat-sheet.md)** — everything on one page
- **[Complete Documentation Hub](docs/README.md)** — guides, debugging, language spec, and internals
