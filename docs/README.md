# Dewdrop Documentation

Welcome to the documentation for **Dewdrop**, a self-hosted ahead-of-time (AOT) compiler for the **Dew** programming language.

> **Want to try Dew right now?** Follow the 2-minute **[Quick Getting Started](../GETTING_STARTED.md)** guide with one-line `curl` (macOS/Linux) and PowerShell (Windows) installers.

Dew is a statically typed, memory-safe systems language designed for predictability, speed, and tiny resource footprints:

- **Direct-to-SSA compilation (no AST, Dew + C99):** Dewdrop parses both Dew and C99 (`dew cc`) directly into a packed, function-local SSA tape with pure-SSA `TargetProfile`-gated mid-end optimizations (`mem2reg`, inlining, `VEC_PLAN`), and 4-phase backward native emitters across x86-64, AArch64, and RV64. The 99-file self-hosted compiler compiles itself cleanly to a byte-identical fixed point across native and WebAssembly hosts, with on-demand runtime linking and executable dead-function elimination.
- **Checked memory & 100% self-verified formal verification (`--prove-strict`):** Instead of a tracing GC or raw pointers, Dew uses profile-configurable activation-scoped scratch slots (default 256; configurable via `--profile=compact|checked|large` or `--max-scratch-slots=N`), general `Array<T>` element types (including `Array<F64>`/`Array<F32>`, structs, enums, tuples, and struct-owned growable arrays), compact 64-byte-aligned packed `Array<U8>` buffers, generational checked handles (`&T`, `&Array<T>`), bounded arenas, and opt-in `--prove` / `--prove-strict` formal verification (`requires`, `returns`, `invariant`, `decreases`, `prove`, `proof`, `spec fn`, `lemma`, `forall`, `by bmc(N)`) backed by a strictly `K_CORE`-bound linear proof-tape kernel and optimizer fact promotion. All **363/363 `.dew` files** across Dewdrop are formally verified under `--prove-strict` with zero `assume` statements. Stale references and out-of-bounds accesses deterministically trap (exit code `70`) rather than corrupting memory.
- **Native and WebAssembly targets:** Emit standalone, libc-free Linux executables (`x86_64`, `aarch64`, and `riscv64` with Zba/Zbb bitmanip and bare-metal S-mode/OpenSBI kernel support), native macOS and Windows binaries with full stdlib I/O, filesystem, process, and networking parity, C99 executables backed by pure-Dew `libc_*` modules, or multi-memory WebAssembly modules for WASI Preview 1, adapter-free WASI 0.2 (`wasm32-wasip2`), Facet 0.1, and JavaScript/TypeScript ESM (`wasm32-js`).
- **Structured concurrency and SIMD:** Built-in lexically scoped `spawn`/`join` tasks with static once-only join verification, plus 128-bit SIMD vectors, optional FP16 arithmetic, and unified mid-end `VEC_PLAN` loop auto-vectorization across x86-64 (AVX2/FMA/BMI), AArch64 (128-bit NEON), RV64 (scalar RV64GC + Zba/Zbb default; `--rvv` for VLEN-agnostic RVV 1.0), and Wasm32 (128-bit SIMD).
- **Self-hosted all the way down:** The compiler (`self_host/`), production runtime (`runtime/checked/`, `runtime/driver/`), CLI/linker/test/bench/disassembler/fuzzers (`tooling/`), streaming formatter (`tooling/fmt/`), Wasm-backed LSP core (`tooling/analysis/`), and debugger (`dewbug/`) are all written in Dew itself.

---

## Choose Your Reading Path

### New to Dew?
Start here to install the toolchain, run your first program and tests, and learn the core language:

0. **[2-Minute Quickstart](../GETTING_STARTED.md)** — One-line macOS/Linux (`curl`) and Windows (PowerShell) install, first program, `dew test`, `dew fmt`, `dew bench`, and `dew build`.
1. **[Getting Started](guide/01-getting-started.md)** — Install or build from source, compile and run native, WASI, and `wasm-js` programs, configure `dew.json` and automatic stdlib resolution, and run tests, benchmarks, and formatting.
2. **[A Tour of Dew](guide/02-language-tour.md)** — Syntax, literals (decimal/hex/binary, char, `w"..."`), strict typing (no implicit promotions), `local` file-private visibility, type-namespaced functions and value/ref method aliasing, up to 32 function parameters, `for`/`while` loops, opt-in recursion, `#feature` flags, and common pitfalls for newcomers.
3. **[Data Modeling, Generics & Pattern Matching](guide/03-types-and-patterns.md)** — Products (tuples), structs (including struct-owned growable arrays), algebraic enums, the built-in `Option`/`Result` prelude, recursive types, generics, exhaustive `match`, and `is` pattern tests.
4. **[Memory, Ownership, Arrays & Checked References](guide/04-memory-arrays-and-references.md)** — How Dew achieves memory safety without a GC: profile-configurable scratch slots, general `Array<T>` element types (including `Array<F64>`/`Array<F32>`), packed `Array<U8>`, copy-by-value vs. `&` borrowing (`&T`), generational handles, and strings.
5. **[Standard Library Handbook](guide/05-stdlib-handbook.md)** — Practical examples and signature reference for all 74 modules: core enums, SWAR/SIMD bulk byte & UTF-8 kernels, high-performance collections, typed binary buffers (`binbuf.dew`), Zig-style buffered streams & console I/O (`io.dew`), CLI arguments/flags/env/path/process/platform, sync filesystem (`fs.dew`), IPv4/IPv6 TCP+UDP (`sockets.dew`), host TLS (`tls.dew`), JSON/YAML/TOML/CSV/glob/SemVer/UUID, streaming crypto (SHA-256/SHA-512/BLAKE3/HKDF/PBKDF2), DEFLATE/zlib/gzip compression, math, URLs, Base64/hex, clocks, HTTP/1.1, PRNG, atomics/locks, native systems/kernel primitives, WASI/Facet bindings, 11 pure-Dew C99 `libc_*` modules, and type-namespaced methods across 55 of 56 auto-resolved modules.

### Building Real Applications & Packages?
**[Installing and publishing Dew packages](dewpkg.md)** — Use `dewpkg` to install registry or local packages, pack source capsules, and replay a version-1 lockfile offline.

6. **[Testing, Benchmarking, Targets, Linking & FFI](guide/06-testing-targets-and-ffi.md)** — First-class `dew test` and `dew bench` (`black_box`), `dew fmt`, `dew build --target=wasm-js`, cross-compilation (`-Dtarget`, `-Dos`), linking native/WASI/WASI 0.2/Facet binaries, `extern` FFI blocks, `dew.lock` resolution, and VS Code / LSP / debugging setup.

### Going Deeper: Performance, Concurrency & Systems
7. **[Scoped Concurrency & SIMD Programming](guide/07-concurrency-and-simd.md)** — Parallel `spawn`/`join` tasks, static call-graph and join proofs, worker-pool tuning, 128-bit SIMD intrinsics, `-fp16` targets (x86-64, AArch64, RV64, Wasm), and automatic compiler loop vectorization.
8. **[Freestanding Dew & Compiler Internals](guide/08-freestanding-and-internals.md)** — Writing `freestanding;` Dew with raw memory/atomics/platform bindings, how the AST-free retained-tape compiler works across its 99 files, self-hosting fixed points, and compiler architecture.

### Need a Quick Lookup?
9. **[Quick Reference & Cheat Sheet](guide/09-cheat-sheet.md)** — Syntax, types, operator precedence, patterns, built-ins, compiler limits, and CLI flags on one scannable page.

---

## Debugging & Tooling Guides

| Document | Purpose |
| --- | --- |
| [Debugging Guide (`dewbug`)](debugging-guide.md) | Building with `--debug-info` / `--debug-runtime=inspect`, VS Code `dewbug` setup, stepping/watch/task/optimized/self-host walkthroughs, and split-symbol bundles. |
| [Debugging Architecture & Internals](debugging-architecture.md) | Self-hosted `dewbug` module architecture, `OP_DEBUG`, `DEWDBG02`/`DEWTYP01`/`DEWSRC01`/`DEWRT001` formats, DAP capability matrix, platform host status, resource limits, and performance baselines. |

---

## Formal Specifications & Engineering Contracts

Alongside the human-readable guides above, this repository maintains normative technical specifications, platform contracts, and benchmark records:

| Document | Purpose |
| --- | --- |
| [Dew Language Specification](dew-syntax.md) | Normative grammar, type system, `local` visibility, `&T` references, `b'x'` byte literals, memory model, ABI rules, limits, and native/kernel primitives. |
| [Formal Verification Specification](formal-verification.md) | First-class `--prove` contracts (`requires`, `returns`, `invariant`, `decreases`, `prove`, `proof`), trusted linear proof-tape checker, shared semantics JIT, and optimizer fact promotion. |
| [C99 Frontend & Pure-Dew libc (`dew cc`)](c99.md) | Direct-to-SSA C99 compiler (`dew cc`), streaming preprocessor, mixed `.c` + `.dew` builds, bundled headers, and 11 demand-resolved pure-Dew `libc_*` modules. |
| [CLI Specification](cli.md) | Canonical `dew` subcommands (`build`, `run`, `check`, `cc`, `test`, `bench`, `fmt`, `debug`, `dump`), standalone binaries (`dewlink`, `dewtest`, `dewbench`, `dewfmt`, `dewbug`, `dewdis`, `dewpkg`), flags, exit codes, and `dew.json` discovery. |
| [Self-Host Compiler Notes](self-host.md) | Self-hosted compiler build, 3 native 4-phase backward emitters, unified `VEC_PLAN`, IR verifier/fuzzers, release stripping, coverage summary, and fixed-point verification. |
| [IR SSA Tape Opcodes](ir-opcodes.md) | Authoritative 7-word SSA tape opcodes (`self_host/00_schema/ir_opcodes.dew`), parallel debug side-table, and `dew dump ir` disassembly format. |
| [Mid-End `VEC_PLAN` IR](internals/vec-plan-ir.md) | Unified `TargetProfile`-gated auto-vectorization DAG IR and 4-ISA lowering (`x86_64`, `aarch64`, `riscv64`, `wasm32`). |
| [Runtime Specification & Platform Contract](runtime.md) | `freestanding;` ABI, `dew.raw`/`dew.platform`/`dew.address`, atomics, per-hart scratch context, profile-configurable caps, OS syscall tables, scoped task executor, linking, target support matrix, and performance measurements. |
| [Native ABI Specification](native-abi.md) | Native scalar/aggregate layouts (`#repr`, `#align`), zero-niche `Option<T>`, ELF64 static sections, and bare-metal kernel profile (`--os=none --profile=kernel`). |
| [Memory Model Specification](memory-model.md) | Dual-layer checked vs. explicit `unsafe` native memory provenance, aliasing, initialization, and hardware atomic orderings. |
| [Bare-Metal Boot Shims](../boot/README.md) | Canonical RV64 OpenSBI S-mode boot/trap shim (`boot/rv64_sbi_entry.S`) and Sv39 Hello Kernel workflow. |
| [Binary Encoders](encoders.md) | Self-hosted x86-64, AArch64, RV64 (GC + Zba/Zbb + S-mode privileged + RVV 1.0), and Wasm encoders, LLVM MC verification, and reference tables. |
| [Compile-Time Baseline & Quadratic Audit](perf/compile-time-baseline.md) | `--time-passes` methodology, per-pass scaling measurements, and verified $O(N^2)$ elimination record. |
| [Tape Optimization TODO](tape-optimization-todo.md) | Active SSA-tape scaling blockers and high-impact benchmark passes (with parked ideas and completed audit history in [archive/tape-ideas.md](archive/tape-ideas.md)). |
| [Releasing Dewdrop](releasing.md) | Tag-triggered release pipeline, target archives, `@dewlang/cli` npm publishing, and VS Code VSIX publishing. |
| [Formal verification](formal-verification.md) | First-class `--prove` verification syntax, trusted linear proof-tape kernel, optimizer fact bridge, and self-hosted compiler verification (`just check-self-host-prove`). |
| [Retained-Tape Scaling](retained-tape-scaling.md) | Wall-time and peak-RSS scaling benchmarks (up to 16,384 routines) and historical 40-file self-build timings. |
| [Stage 0 Contract](stage-0.md) | Historical hard-slice grammar, exact records/roots, and early compiler stage design. |
| [Checked Storage Layout](../runtime/checked/layout.md) | Byte-level layout of the checked runtime context, scratch slots, and arena. |
| [Compiler Host Layout](../runtime/driver/layout.md) | Driver state record, source windows, feature B-tree, and packed retained-tape format. |
| [Standard Library README](../stdlib/README.md) | Concise shelf overview and module verification commands in `stdlib/`. |
