# Getting Started with Dewdrop

Get up and running with **Dew** and the self-hosted **Dewdrop** compiler in two minutes.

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
  curl -fsSL https://dewdrop.sh/install.sh | sh -s -- --version v0.6.0 --dir "$HOME/.local/dewdrop"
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

## 3. Run Your Tests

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
dew hello.dew > hello.o
dew link hello.o -o hello
./hello
echo $?   # 42
```

For a one-step build, use `dew build -o hello hello.dew` (`-o hello.exe` on Windows).

### WebAssembly (WASI Preview 1 or WASI 0.2)

```sh
dew --target=wasm32-wasi hello.dew > hello.wasm
dew link --target wasm32-wasi hello.wasm -o hello-wasi.wasm
wasmtime run -W multi-memory=y hello-wasi.wasm
echo $?   # 42
```

Use `--target wasm32-wasip2` for a WASI 0.2 component.

### JavaScript / TypeScript ESM bundle (`wasm-js`)

```sh
dew build --target=wasm-js -o dist/hello hello.dew
```

This emits `dist/hello.wasm`, `dist/hello.mjs`, and `dist/hello.d.ts` ready to import from Node.js, Deno, Bun, or the browser.

### Console I/O and CLI flags (`stdlib/io.dew`, `stdlib/flags.dew`)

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

## 5. Everyday Tools Built Into `dew`

To install project dependencies on Linux, run `dewpkg install` in a directory
with a `dew.json` manifest. See the [package guide](docs/dewpkg.md) for a local,
offline example.

| Task | Command |
| --- | --- |
| **Build & run (cached)** | `dew run hello.dew` *(auto-resolves stdlib modules; pass `--` to forward program args)* |
| **Build native / WASI / JS** | `dew build -o hello hello.dew` / `dew build --target=wasm-js -o dist/app app.dew` |
| **Compile C99 (`dew cc`)** | `dew cc -O3 -o hello hello.c` *(direct-to-SSA C99 frontend + streaming preprocessor + pure-Dew libc)* |
| **Formal verification** | `dew check --prove hello.dew` / `dew build --prove -o hello hello.dew` *(see [docs/formal-verification.md](docs/formal-verification.md))* |
| **Type-check only** | `dew check hello.dew` |
| **Format code** | `dew fmt hello.dew` *(native compiled binary on Linux, macOS, and Windows; add `--check` for CI)* |
| **Run tests** | `dew test` *(auto-discovers `src/**/*.dew` and `tests/**/*.dew`)* |
| **Run benchmarks** | `dew bench` *(runs `bench "..." { ... }` blocks with `black_box`)* |
| **Debug natively** | `dew debug` *(launches the 100% self-hosted zero-libc `dewbug` DAP debugger)* |
| **Inspect SSA IR** | `dew dump ir hello.dew` *(add `--guards` or `--no-optimize`)* |
| **Compile object** | `dew compile -o app.o app.dew` *(auto-resolves stdlib; add `--no-auto-stdlib` to opt out)* |

Editor support (TextMate syntax highlighting, Wasm-backed LSP, formatting, and integrated native debugging via `dewbug`) lives in [`editors/vscode/`](editors/vscode/).
Other standalone binaries shipped with the toolchain include `dewlink` (linker with bare-metal `--os none` support), `dewdis` (ELF/Wasm disassembler), and Linux `dewpkg` (`dew install`).

---

## Next Steps

- **[Full Getting Started & Project Workflow](docs/guide/01-getting-started.md)** — multi-file packages, writing files, and compiler options
- **[A Tour of Dew](docs/guide/02-language-tour.md)** — syntax, strict numeric typing, control flow, and `#feature` flags
- **[Standard Library Handbook](docs/guide/05-stdlib-handbook.md)** — all 74 stdlib modules (console I/O, CLI flags, collections, streams, FS, TCP/UDP, TLS, JSON/YAML/TOML/CSV, crypto, compression, math, atomics/locks, HTTP, and 11 pure-Dew C99 `libc_*` modules)
- **[C99 Frontend (`dew cc`)](docs/c99.md)** — compiling C99 and mixed `.c` + `.dew` programs direct-to-SSA with pure-Dew libc
- **[Formal Verification (`--prove`)](docs/formal-verification.md)** — first-class contracts, proof-tape verification, and optimizer fact promotion
- **[Quick Reference & Cheat Sheet](docs/guide/09-cheat-sheet.md)** — everything on one page
- **[Complete Documentation Hub](docs/README.md)** — guides, debugging, language spec, and internals
