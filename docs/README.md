# Dewdrop Documentation

Welcome to the documentation for **Dewdrop**, a self-hosted ahead-of-time (AOT) compiler for the **Dew** programming language.

> **Want to try Dew right now?** Follow the 2-minute **[Quick Getting Started](../GETTING_STARTED.md)** guide with one-line `curl` (macOS/Linux) and PowerShell (Windows) installers.

Dew is a statically typed, memory-safe systems language designed for predictability, speed, and tiny resource footprints:

- **Direct-to-SSA compilation (no AST):** Dewdrop parses source directly into a packed, function-local SSA tape. The 60-file self-hosted compiler compiles itself cleanly to a byte-identical fixed point across native and WebAssembly hosts, with on-demand runtime linking and executable dead-function elimination.
- **Checked memory without garbage collection:** Instead of a tracing GC or raw pointers, Dew uses 256 activation-scoped scratch slots, general `Array<T>` element types (including structs, enums, tuples, and struct-owned growable arrays), compact 64-byte-aligned packed `Array<U8>` buffers, generational checked handles (`Ref<T>`, `Ref<Array<T>>`), and bounded arenas. Stale references and out-of-bounds accesses deterministically trap (exit code `70`) rather than corrupting memory.
- **Native and WebAssembly targets:** Emit standalone, libc-free Linux executables (`x86_64`, `aarch64`, and `riscv64`), native macOS and Windows binaries with full stdlib I/O, filesystem, process, and networking parity, or multi-memory WebAssembly modules for WASI Preview 1, adapter-free WASI 0.2 (`wasm32-wasip2`), Facet 0.1, and JavaScript/TypeScript ESM (`wasm32-js`).
- **Structured concurrency and SIMD:** Built-in lexically scoped `spawn`/`join` tasks with static once-only join verification, plus 128-bit SIMD vectors, optional FP16 arithmetic, and loop auto-vectorization across x86-64 (AVX2/FMA/BMI), AArch64 (128-bit NEON), RV64 (scalar RV64GC default; `-Drvv=true` for VLEN-agnostic RVV 1.0), and Wasm.
- **Self-hosted all the way down:** The compiler (`self_host/`), production runtime (`runtime/checked/`, `runtime/driver/`), streaming formatter (`tooling/fmt/`), Wasm-backed LSP core (`tooling/analysis/`), and debugger (`dewbug/`) are all written in Dew itself.

---

## Choose Your Reading Path

### New to Dew?
Start here to install the toolchain, run your first program and tests, and learn the core language:

0. **[2-Minute Quickstart](../GETTING_STARTED.md)** — One-line macOS/Linux (`curl`) and Windows (PowerShell) install, first program, `dew test`, `dew fmt`, `dew bench`, and `dew build`.
1. **[Getting Started](guide/01-getting-started.md)** — Install or build from source, compile and run native, WASI, and `wasm-js` programs, configure `dew.json` and automatic stdlib resolution, and run tests, benchmarks, and formatting.
2. **[A Tour of Dew](guide/02-language-tour.md)** — Syntax, literals, strict typing (no implicit promotions), type-namespaced functions and value/ref method aliasing, up to 32 function parameters, `for`/`while` loops, opt-in recursion, `#feature` flags, and common pitfalls for newcomers.
3. **[Data Modeling, Generics & Pattern Matching](guide/03-types-and-patterns.md)** — Products (tuples), structs (including struct-owned growable arrays), algebraic enums, the built-in `Option`/`Result` prelude, recursive types, generics, exhaustive `match`, and `is` pattern tests.
4. **[Memory, Ownership, Arrays & Checked References](guide/04-memory-arrays-and-references.md)** — How Dew achieves memory safety without a GC: 256 scratch slots, general `Array<T>` element types, packed `Array<U8>`, copy-by-value vs. `&` borrowing, generational handles, and strings.
5. **[Standard Library Handbook](guide/05-stdlib-handbook.md)** — Practical examples and signature reference for all 58 modules: core enums, SWAR/SIMD bulk byte & UTF-8 kernels, high-performance collections, typed binary buffers (`binbuf.dew`), Zig-style buffered streams & console I/O (`io.dew`), CLI arguments/flags/env/path/process/platform, sync filesystem (`fs.dew`), IPv4/IPv6 TCP+UDP (`sockets.dew`), host TLS (`tls.dew`), JSON/YAML/TOML/CSV/glob/SemVer/UUID, streaming crypto (SHA-256/SHA-512/BLAKE3/HKDF/PBKDF2), DEFLATE/zlib/gzip compression, ULP-gated math, URLs, Base64/hex, clocks, HTTP/1.1, PRNG, atomics/locks, native systems/kernel primitives, WASI/Facet bindings, and type-namespaced methods across 39 modules.

### Building Real Applications & Packages?
**[Installing and publishing Dew packages](dewpkg.md)** — Use `dewpkg` to install registry or local packages, pack source capsules, and replay a version-1 lockfile offline.

6. **[Testing, Benchmarking, Targets, Linking & FFI](guide/06-testing-targets-and-ffi.md)** — First-class `dew test` and `dew bench` (`black_box`), `dew fmt`, `dew build -Dtarget=wasm-js`, cross-compilation (`-Dtarget`, `-Dos`), linking native/WASI/WASI 0.2/Facet binaries, `extern` FFI blocks, `dew.lock` resolution, and VS Code / LSP / debugging setup.

### Going Deeper: Performance, Concurrency & Systems
7. **[Scoped Concurrency & SIMD Programming](guide/07-concurrency-and-simd.md)** — Parallel `spawn`/`join` tasks, static call-graph and join proofs, worker-pool tuning, 128-bit SIMD intrinsics, `-fp16` targets (x86-64, AArch64, RV64, Wasm), and automatic compiler loop vectorization.
8. **[Freestanding Dew & Compiler Internals](guide/08-freestanding-and-internals.md)** — Writing `freestanding;` Dew with raw memory/atomics/platform bindings, how the AST-free retained-tape compiler works across its 60 files, self-hosting fixed points, and compiler architecture.

### Need a Quick Lookup?
9. **[Quick Reference & Cheat Sheet](guide/09-cheat-sheet.md)** — Syntax, types, operator precedence, patterns, built-ins, compiler limits, and CLI flags on one scannable page.

---

## Debugging & Tooling Guides

| Document | Purpose |
| --- | --- |
| [Source Debugging Overview](debugging.md) | Building with `--debug-info`, inspecting Dew programs in LLDB and VS Code. |
| [Debugging Tutorial](debugging-tutorial.md) | Step-by-step walkthrough of breakpoints, watches, compound values, and task debugging. |
| [Dew DAP Service & VS Code Extension](dew-debugger.md) | Full VS Code extension setup, DAP requests, watches, and task inspection. |
| [`dewbug` Self-Hosted Debugger](dewbug.md) | Architecture and usage of Dewdrop's 100% self-hosted zero-libc Dew debugger (`just dewbug`). |
| [Platform Debugging & Symbols](debugging-platforms.md) | Linux x86-64/AArch64/RV64, macOS `.dSYM`, and Windows `.pdb` verification and symbol pairing. |
| [Wasmtime Core WASI Debugging](debugging-wasmtime.md) | Source debugging core WASI commands under Wasmtime 51.0.1. |
| [Debugging Runtime & Model](debugging-runtime.md) | Checked-runtime inspection hooks (`DEWRT01`), [debug metadata model](debugging-model.md), and [performance notes](debugging-performance.md). |

---

## Formal Specifications & Engineering Contracts

Alongside the human-readable guides above, this repository maintains normative technical specifications, platform contracts, and benchmark records:

| Document | Purpose |
| --- | --- |
| [Dew Language Specification](dew-syntax.md) | Normative grammar, type system, memory model, ABI rules, limits, and front-end discrepancies. |
| [Self-Host Compiler Notes](self-host.md) | Self-hosted compiler build, release stripping, coverage summary, and fixed-point verification. |
| [Runtime Platform Contract](runtime-platform.md) | Native OS services, scoped task executor contract, and native/Wasm command linking. |
| [Freestanding Runtime Foundation](runtime-foundation.md) | `freestanding;` unit rules, `dew.raw` / `dew.platform` / `dew.address`, atomics, and OS syscall tables. |
| [Production Runtime Migration](runtime-migration.md) | Target support & verification matrix, clean no-Zig build steps, and performance measurements. |
| [Runtime Dependency Inventory](runtime-inventory.md) | Inventory of checked runtime primitives and platform contracts. |
| [Binary Encoders](encoders.md) | Machine-code and Wasm encoder APIs, opcode catalogs, and regeneration instructions. |
| [Lean proofs](../proofs/README.md) | Which source programs, emitted artifacts, analyzer transformations and runtime operations have machine-checked guarantees, and how to run the checks. |
| [Retained-Tape Scaling](retained-tape-scaling.md) | Wall-time and peak-RSS scaling benchmarks (up to 16,384 routines) and 40-file self-build timings. |
| [Stage 0 Contract](stage-0.md) | Historical hard-slice grammar, exact records/roots, and early compiler stage design. |
| [Checked Storage Layout](../runtime/checked/layout.md) | Byte-level layout of the checked runtime context, scratch slots, and arena. |
| [Compiler Host Layout](../runtime/driver/layout.md) | Driver state record, source windows, feature B-tree, and packed retained-tape format. |
| [Standard Library README](../stdlib/README.md) | Concise shelf overview and module verification commands in `stdlib/`. |
