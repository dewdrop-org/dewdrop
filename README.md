<img src="assets/icon.svg" width="64" height="64" alt="">

# Dewdrop

Dewdrop is a self-hosted ahead-of-time (AOT) compiler for the **Dew** programming language, bootstrapped with Goose v2026.5. It compiles a forward-parsed, AST-free, checked SSA tape to native ELF64 objects (`x86_64`, `aarch64`, and `riscv64`) for static zero-libc Linux, macOS, and Windows executables, as well as multi-memory WebAssembly modules (`wasm32-wasi`, adapter-free WASI 0.2, `wasm32-unknown`, Facet 0.1, and `wasm32-js` ESM + TypeScript bundles).

## Quick Install

**macOS & Linux:**
```sh
curl -fsSL https://raw.githubusercontent.com/jtenner/dewdrop/master/scripts/install.sh | sh
```

**Windows (PowerShell):**
```powershell
irm https://raw.githubusercontent.com/jtenner/dewdrop/master/scripts/install.ps1 | iex
```

**New to Dewdrop?** Start with the 2-minute [Getting Started](GETTING_STARTED.md) guide, or browse the full [Documentation Hub](docs/README.md) — covering the [Language Tour](docs/guide/02-language-tour.md), [Memory & Checked References](docs/guide/04-memory-arrays-and-references.md), the [Standard Library Handbook](docs/guide/05-stdlib-handbook.md), [Testing, Benchmarking & Targets](docs/guide/06-testing-targets-and-ffi.md), [Scoped Concurrency & SIMD](docs/guide/07-concurrency-and-simd.md), [Freestanding Dew & Compiler Internals](docs/guide/08-freestanding-and-internals.md), [Source Debugging & `dewbug`](docs/dewbug.md), and the [Quick Reference Cheat Sheet](docs/guide/09-cheat-sheet.md).

## Building from Source

Build the bootstrap with Goose v2026.5, a C compiler, Bash, and `just`. Install Python 3.11 or newer, Clang, and LLD to build and link the checked Dew runtime. Install WABT and Binaryen 134.a for Wasm linking, and Wasmtime 51.0.1 + `wasm-tools` for WASI execution and WASI 0.2 components. If you use mise, run `mise trust && mise install` in this checkout to install the pinned tools. Run `just --list` to see the available recipes.

```sh
just self-host
./dew -Dtarget=x86_64 fixtures/reference.dew > build/reference.o
./dew -Dtarget=aarch64 fixtures/reference.dew > build/reference-arm.o
./dew -Dtarget=riscv64 fixtures/reference.dew > build/reference-rv.o
./dew -Dtarget=wasm32-wasi fixtures/reference.dew > build/reference-wasi.wasm
./dew build -Dtarget=wasm-js -o build/reference-js fixtures/reference.dew
```

Use `-Dtarget=TARGET` to select `x86_64`, `aarch64`, `riscv64`, `wasm32-wasi`, `wasm32-unknown`, or `wasm32-js` (`wasm-js`). Use `--check` with the Goose bootstrap compiler (`build/dewdrop`) to validate a single source file without emitting an object.

AArch64 uses Advanced SIMD. RV64 uses the LP64D ABI and requires RVV 1.0 with VLEN of at least 128 bits for objects that use SIMD. Add `-fp16` to select packed F16 arithmetic. The x86-64 profile requires AVX-512 FP16 and VL, AArch64 requires the FP16 extension, RV64 requires Zvfh, and Wasm requires the FP16 proposal.

## CLI Workflows

**Dew packages (Linux):** `dewpkg install` resolves the dependencies in
`dew.json` and writes `dew.lock`. Use `dewpkg install ./package.dpa` for a local
source capsule, or `dewpkg pack` to make one. The installer is written in Dew;
build it with `just dewpkg`. See [Installing and publishing Dew packages](docs/dewpkg.md).

The `dew` CLI wraps the self-hosted compiler and project tooling:

- **Compile:** `dew [OPTIONS] [SOURCE ...] > output`
- **Test:** Declare `test "description" { ... }` blocks and run `dew test` (natively, `-Dtarget=wasm32-wasi`, `-Dtarget=wasm32-wasip2`, or `-Druntime=slipstream`). See [Test declarations](docs/dew-syntax.md#23-test-declarations).
- **Benchmark:** Declare `bench "name" { ... }` blocks with `black_box(x)` and run `dew bench` (supports `--save`, `--compare`, `--json`, and `-Dtarget=...`).
- **Format:** Run `dew fmt [--check] [--stdout] [--indent N] [FILE ...]` or standalone `dewfmt` (zero-AST streaming formatter; build all tiny standalone tool binaries with `just tools`, or individually via `just dew`, `just dewlink`, `just dewfmt`, `just dewbug`, `just dewtest`, `just dewbench`).
- **JavaScript / TypeScript ESM:** Run `dew build -Dtarget=wasm-js -o dist/app app.dew` to emit `.wasm`, `.mjs`, and `.d.ts`.
- **Editor & Debugging:** [`editors/vscode/`](editors/vscode/) provides TextMate highlighting, a Wasm-backed LSP (`just language-service`), formatting, and source debugging backed by [`dewbug`](docs/dewbug.md) (`just dewbug`) or LLDB ([Debugging guide](docs/debugging.md)).

## Verification Suites

Run `just check-cross` with Clang, LLD, LLVM objdump, GNU readelf, and QEMU user-mode AArch64 and RV64 emulators. It links the generated objects with the Linux runtime and checks SIMD and SSA behavior, register pressure, the C ABI, and callback and trap paths.

The [Dew source compatibility profile](docs/dew-syntax.md) supports structs, algebraic enums, pattern matching, generics, and top-of-function `guard` preconditions (`guard <pure Bool> panic` / `guard <pure Bool> return [expr]`, inlined and statically eliminated at direct call sites) using the reference Dew syntax. See the [executable example](fixtures/reference.dew).

Run `just check-encoders` for the standalone suite covering the broad x86, AArch64, RISC-V, and Wasm encoding APIs. See the [encoder documentation](docs/encoders.md) for dependencies, opcode coverage, and regeneration instructions.

Run the core checker with Goose, Clang, LLD, GCC, GNU BFD ld, LLVM objdump, llvm-mc, llvm-objcopy, GNU readelf, WABT, and a Python environment with the pinned Wasmtime binding:

```sh
python3 -m venv build/check-env
build/check-env/bin/python -m pip install -r requirements-check.txt
just PYTHON=build/check-env/bin/python check
```

The [runtime platform contract](docs/runtime-platform.md) describes how to link native, WASI, and Facet commands. The Linux runtime links statically with no libc on x86-64, AArch64, and RV64 (opting into host OpenSSL only when `stdlib/tls.dew` is linked).
`just check-wasm-runtime` runs linked WASI and Facet commands. `just check-desktop` checks macOS and Windows adapters (`just WINE=/path/to/wine check-desktop` on Linux).

`just self-host` builds the 40-file Dew-written compiler as a standalone executable (`build/dewdrop-dew`).
`just check-self-host-native` and `just check-self-host-native-rebuild` verify parity and the byte-identical self-hosting fixed point natively and under Wasmtime. See [self-host build and coverage](docs/self-host.md) and the [build and verification matrix](docs/runtime-migration.md).
Pass [standard library source files](stdlib/README.md) (35 modules covering collections, SWAR, Zig-style streams, sync FS, IPv4/IPv6 TCP+UDP, host TLS, JSON, HTTP, and WASI/Facet) alongside your application, and run `just check-stdlib-modules` and `just check-io-net-tls-wasi2`.

Additional feature gates: `just check-scoped-tasks`, `just check-foreign-imports`, `just check-wasm-js`, `just check-wide-params`, `just check-bench`, `just check-fmt`, `just check-language-service`, and `just check-dewbug`.

See the [Stage 0 contract](docs/stage-0.md) for the original hard-slice grammar, ownership model, host ABI, and Slipstream reuse audit.

## License

Dewdrop uses the [Dewdrop Attribution License 1.0](LICENSE), a custom license
based on MIT. Commercial products and services built with Dewdrop must show
the linked credit below where users can readily find it, including when
Dewdrop is used only during the build. Forks must put the second credit in
their top-level README.

**Commercial products and services**

```markdown
[Built with dewdrop.](https://github.com/jtenner/dewdrop)

Dewdrop by Joshua Tenner.
```

**Fork README**

```markdown
[Forked from dewdrop.](https://github.com/jtenner/dewdrop)

Dewdrop by Joshua Tenner.
```

The [encoder provenance and notices](docs/encoders.md#source-data-and-regeneration)
describe the separately licensed materials.
