<img src="assets/icon.svg" width="64" height="64" alt="">

# Dewdrop

Dewdrop is an ahead-of-time compiler written in Goose. It compiles a forward-parsed, checked SSA tape to Linux x86-64, AArch64, and RV64 ELF objects or multi-memory WebAssembly modules.

**New to Dewdrop?** Start with the [Documentation Hub](docs/README.md) — covering [Getting Started](docs/guide/01-getting-started.md), the [Language Tour](docs/guide/02-language-tour.md), [Memory & Checked References](docs/guide/04-memory-arrays-and-references.md), the [Standard Library Handbook](docs/guide/05-stdlib-handbook.md), [Scoped Concurrency & SIMD](docs/guide/07-concurrency-and-simd.md), [Freestanding Dew & Compiler Internals](docs/guide/08-freestanding-and-internals.md), and the [Quick Reference Cheat Sheet](docs/guide/09-cheat-sheet.md).

Build the bootstrap with Goose v2026.4, a C compiler, Bash, and `just`. Install Python 3.11 or newer, Clang and LLD to build and link the checked Dew runtime. Install WABT and Binaryen 133 for Wasm linking. If you use mise, run `mise trust && mise install` in this checkout to install the pinned tools. Run `just --list` to see the available recipes. Use `-Dtarget=TARGET` to select an output target explicitly. Use `--check` with the bootstrap compiler to validate a source file without emitting an object.

```sh
just
build/dewdrop -Dtarget=x86_64 fixtures/hard_slice.dw build/hard_slice.o
build/dewdrop -Dtarget=aarch64 fixtures/hard_slice.dw build/hard_slice-arm.o
build/dewdrop -Dtarget=riscv64 fixtures/hard_slice.dw build/hard_slice-rv.o
build/dewdrop -Dtarget=wasm32-unknown fixtures/hard_slice.dw build/hard_slice.wasm
build/dewdrop -Dtarget=wasm32-wasi fixtures/hard_slice.dw build/hard_slice-wasi.wasm
```

AArch64 uses Advanced SIMD. RV64 uses the LP64D ABI and requires RVV 1.0 with VLEN of at least 128 bits for objects that use SIMD. Add `-fp16` to select packed F16 arithmetic. The x86-64 profile requires AVX-512 FP16 and VL, AArch64 requires the FP16 extension, RV64 requires Zvfh, and Wasm requires the FP16 proposal.

Run `just check-cross` with Clang, LLD, LLVM objdump, GNU readelf, and QEMU user-mode AArch64 and RV64 emulators. It links the generated objects with the Linux runtime and checks SIMD and SSA behavior, register pressure, the C ABI, and callback and trap paths.

The [Dew source compatibility profile](docs/dew-syntax.md) supports structs, algebraic enums, pattern matching, and generics using the reference Dew syntax. See the [executable example](fixtures/reference.dew).

Run `just check-encoders` for the standalone suite covering the broad x86, AArch64, RISC-V, and Wasm encoding APIs. See the [encoder documentation](docs/encoders.md) for dependencies, opcode coverage, and regeneration instructions.

Run the checker with Goose, Clang, LLD, GCC, GNU BFD ld, LLVM objdump, llvm-mc, llvm-objcopy, GNU readelf, WABT, and a Python environment with the pinned Wasmtime binding.

```sh
python3 -m venv build/check-env
build/check-env/bin/python -m pip install -r requirements-check.txt
just PYTHON=build/check-env/bin/python check
```

The [runtime platform contract](docs/runtime-platform.md) describes how to link native, WASI, and Facet
commands. The Linux runtime links with no libc on x86-64, AArch64, and RV64.
`just check-wasm-runtime` runs the linked WASI and Facet commands. `just check-desktop` checks the macOS
and Windows adapters. Use `just WINE=/path/to/wine check-desktop` to run the Windows x86-64 command.

`just self-host` builds the current Dew-written compiler as a Linux x86-64 executable.
`just check-self-host-native` checks its Wasm output against the Goose bootstrap and
records wall time and peak RSS. See the [self-host build and coverage](docs/self-host.md).
The [build and verification matrix](docs/runtime-migration.md) records platform and packaging coverage.
Pass [standard library source files](stdlib/README.md#library-modules) alongside your application.

Declare package tests with `test "description" { ... }` and run them from your project with
`dew test`. Native compiler archives include the `dew` command. From a source
checkout, build with `just self-host` and put the checkout directory on PATH
or link its `dew` entry into a PATH directory.
See [Test declarations](docs/dew-syntax.md#23-test-declarations) for test builds and WASI execution.

The checker compares the machine encoders against LLVM's assembler, validates a standalone Wasm module, builds the compiler twice, links and runs the native fixture, runs the Wasm fixture with Wasmtime, compares both with 48 golden bytes, runs the Dew compatibility fixture on both targets, and checks rejection and trap paths. It writes its report and artifacts to `build/`.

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
