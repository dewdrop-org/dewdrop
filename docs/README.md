# Dewdrop Documentation

Welcome to the documentation for **Dewdrop**, a 100% self-hosted, **zero-AST polyglot ahead-of-time (AOT) compiler** for **Dew**, **C99**, **Rust**, **Zig**, **Lean 4**, and **K1**.

> **Want to try Dewdrop right now?** Follow the 2-minute **[Quick Getting Started](../GETTING_STARTED.md)** guide with one-line `curl` (macOS/Linux) and PowerShell (Windows) installers.

Dewdrop is designed for predictability, speed, formal soundness, and tiny resource footprints:

- **Unified zero-AST DewIR compiler across six frontends (140 compiler files):** Dewdrop lowers **Dew**, **C99** (`dew cc`), **Rust** (`.rs` + `--cargo`), **Zig 0.17.1** (`.zig`), **Lean 4** (`dew lean` / `dew lake`), and **K1** (`.k1`) directly into strongly-typed 8×32-bit `InstructionTape` (`TapeItem`) SSA rows over a shared Layer-10 `fe_*` substrate and `FeCtVm` comptime VM—with ISA-neutral legalization (`ir_legalize.dew`), Layer-20 SSA-tape NLL borrow checking (`borrow_check.dew`), `TargetProfile`-gated pure-SSA mid-end optimizations (`mem2reg`, inlining, `VEC_PLAN`), and unified `native_bw_core.dew` 4-phase backward emitters across x86-64, AArch64, and RV64. The 140-file self-hosted compiler reproduces itself byte for byte across native and WebAssembly hosts.
- **Real-world Rust, Zig, Lean 4, K1, and C99 compatibility:** Compiles and tests the **top 500 Rust libraries** (Cargo workspaces, `FeCtVm` `build.rs` & `proc-macro` crates, `macro_rules!`, SSA-tape NLL borrow checker) and the **top 500 Zig libraries** (115/115 upstream Zig 0.17.1 behavior tests, 16/16 Zig benchmark suites, isolated per-allocator stacks), delivers full 15-wave native Lean 4 compatibility (CIC kernel, elaborator, tabled SLG typeclasses, tactics, `MetaM`/`Qq`, `.olean`/Lake, 45 `stdlib/lean/` modules, 60-proof corpus), passes 84/84 K1 `suite1` + 20/20 stdlib, and links all six languages together at compile time via universal `#repr(rust)` / `#repr(zig)` / `#repr(k1)` / `#repr(C)` ABI parity.
- **Checked memory & 100% self-verified formal verification (`--prove-strict`):** Instead of a tracing GC or raw pointers, Dew uses profile-configurable activation-scoped scratch slots (default 256; configurable via `--profile=compact|checked|large` or `--max-scratch-slots=N`), general `Array<T>` element types (including `Array<F64>`/`Array<F32>`, structs, enums, tuples, and struct-owned growable arrays), compact 64-byte-aligned packed `Array<U8>` buffers, generational checked handles (`&T`, `&Array<T>`), bounded arenas, and opt-in `--prove` / `--prove-strict` formal verification backed by a strictly `K_CORE`-bound linear proof-tape kernel and Pass D optimizer fact promotion. All **426/426 `.dew` files** across Dewdrop self-verify under `--prove-strict` with zero `assume` statements. Stale references and out-of-bounds accesses deterministically trap (exit code `70`) rather than corrupting memory.
- **Native and WebAssembly targets:** Emit standalone, libc-free Linux executables (`x86_64`, `aarch64`, and `riscv64` with Zba/Zbb bitmanip and bare-metal S-mode/OpenSBI kernel support), native macOS and Windows binaries with full stdlib I/O, filesystem, process, and networking parity, or multi-memory WebAssembly modules for WASI Preview 1, adapter-free WASI 0.2 (`wasm32-wasip2`), Facet 0.1, and JavaScript/TypeScript ESM (`wasm32-js`) with Wasm32 tail calls and 128-bit Wasm SIMD.
- **Self-hosted all the way down:** The compiler (`self_host/`), production runtime (`runtime/checked/`, `runtime/driver/`), CLI/linker/test/bench/disassembler/fuzzers (`tooling/`), streaming formatter (`tooling/fmt/`), Wasm-backed LSP + Proof Infoview (`tooling/analysis/`), and debugger (`dewbug/`) are all written in Dew itself.

---

## Choose Your Reading Path

### New to Dewdrop?
Start here to install the toolchain, run your first program and tests, and learn the core language:

0. **[2-Minute Quickstart](../GETTING_STARTED.md)** — One-line macOS/Linux (`curl`) and Windows (PowerShell) install, first program, polyglot compilation (Rust, Zig, C99, Lean 4, K1), `dew test`, `dew fmt`, `dew bench`, and `dew build`.
1. **[Getting Started](guide/01-getting-started.md)** — Install or build from source, compile and run native, WASI, and `wasm-js` programs, configure `dew.json` and automatic stdlib resolution, and run tests, benchmarks, and formatting.
2. **[A Tour of Dew](guide/02-language-tour.md)** — Syntax, literals (decimal/hex/binary, char, `w"..."`), strict typing (no implicit promotions), `local` file-private visibility, type-namespaced functions and value/ref method aliasing, up to 32 function parameters, `for`/`while` loops, opt-in recursion, `#feature` flags, and common pitfalls for newcomers.
3. **[Data Modeling, Generics & Pattern Matching](guide/03-types-and-patterns.md)** — Products (tuples), structs (including struct-owned growable arrays), algebraic enums, the built-in `Option`/`Result` prelude, recursive types, generics, exhaustive `match`, and `is` pattern tests.
4. **[Memory, Ownership, Arrays & Checked References](guide/04-memory-arrays-and-references.md)** — How Dew achieves memory safety without a GC: profile-configurable scratch slots, general `Array<T>` element types (including `Array<F64>`/`Array<F32>`), packed `Array<U8>`, copy-by-value vs. `&` borrowing (`&T`), generational handles, and strings.
5. **[Standard Library Handbook](guide/05-stdlib-handbook.md)** — Practical examples and signature reference for all 90 modules: core enums, SWAR/SIMD bulk byte & UTF-8 kernels, high-performance collections, typed binary buffers (`binbuf.dew`), Zig-style buffered streams & console I/O (`io.dew`), CLI arguments/flags/env/path/process/platform, sync filesystem (`fs.dew`), IPv4/IPv6 TCP+UDP (`sockets.dew`), host TLS (`tls.dew`), JSON/YAML/TOML/CSV/glob/SemVer/UUID, streaming crypto, DEFLATE/zlib/gzip compression, math, URLs, Base64/hex, clocks, HTTP/1.1, PRNG, atomics/locks, native systems/kernel primitives, WASI/Facet bindings, 11 pure-Dew C99 `libc_*` modules, plus proof/Lean/Rust/Zig/K1 support modules.

### Polyglot Frontends (Rust, Zig, C99, Lean 4, K1)
Compile six languages directly through Dewdrop's unified zero-AST DewIR pipeline and link them into one zero-libc binary:

- **[Rust Frontend, Borrow Checker & Cargo (`*.rs`)](rust.md)** — Zero-AST Rust, Layer-20 SSA-tape NLL borrow checker, `--cargo` workspaces, `FeCtVm` `build.rs` & proc-macros, `macro_rules!`, top-500 crates.io compatibility, and 6-language `#repr(rust)` interop.
- **[Zig Frontend (`*.zig`)](zig.md)** — Zero-AST Zig 0.17.1, `FeCtVm` `comptime`, `--zig-lib-dir`, isolated per-allocator stacks (`zig_rt.dew`), 115/115 behavior + 16/16 benchmark suites, top-500 Zig libraries, and `#repr(zig)`.
- **[C99 Frontend & Pure-Dew libc (`dew cc`)](c99.md)** — Direct-to-SSA C99 compiler, streaming preprocessor, 27 bundled headers, 11 demand-resolved pure-Dew `libc_*` modules, and `--prove-c-ub` CBMC-style verification.
- **[Lean 4 Frontend & Native Prover (`dew lean` / `dew lake`)](lean.md)** — Full native Lean 4 compatibility (CIC kernel, elaborator, tabled SLG typeclasses, tactics, `MetaM`/`Qq`, `.olean`/Lake, 45 `stdlib/lean/` modules, 60-proof corpus) and bidirectional Dew interop.
- **[K1 Frontend (`*.k1`)](k1.md)** — Zero-AST K1 on `fe_*`, `#repr(k1)`, zero-libc `:posix-linux`, 84/84 `suite1` + 20/20 stdlib conformance.
- **[Unified DewIR Multi-Frontend Architecture](plans/unified-dewir-epic.md)** — Design blueprint for the shared Layer-10 `fe_*` substrate, `ir_legalize.dew`, and `native_bw_core.dew`.

### Building Real Applications & Packages?
**[Installing and publishing Dew packages](dewpkg.md)** — Use `dewpkg` to install registry or local packages, pack source capsules, and replay a version-1 lockfile offline.

6. **[Testing, Benchmarking, Targets, Linking & FFI](guide/06-testing-targets-and-ffi.md)** — First-class polyglot `dew test` and `dew bench` (`black_box`), `dew fmt`, `dew build --target=wasm-js`, cross-compilation (`--target`, `--os`), linking native/WASI/WASI 0.2/Facet binaries, `extern` FFI blocks, `dew.lock` resolution, and VS Code / LSP / debugging setup.

### Going Deeper: Performance, Concurrency & Systems
7. **[Scoped Concurrency & SIMD Programming](guide/07-concurrency-and-simd.md)** — Parallel `spawn`/`join` tasks, static call-graph and join proofs, worker-pool tuning, 128-bit SIMD intrinsics, `-fp16` targets (x86-64, AArch64, RV64, Wasm), and automatic compiler loop vectorization.
8. **[Freestanding Dew & Compiler Internals](guide/08-freestanding-and-internals.md)** — Writing `freestanding;` Dew with raw memory/atomics/platform bindings, how the AST-free `InstructionTape` compiler works across its 140 files, self-hosting fixed points, and compiler architecture.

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
| [Dew Language Specification](dew-syntax.md) | Normative grammar, type system, `local` visibility, `&T` references, `b'x'` byte literals, `#repr(C\|packed\|transparent\|k1\|zig\|rust)`, memory model, ABI rules, limits, and native/kernel primitives. |
| [Formal Verification Specification](formal-verification.md) | First-class `--prove` / `--prove-strict` contracts, CBMC-style C99 `--prove-c-ub`, trusted linear `K_CORE` proof-tape checker, shared semantics JIT, Pass D optimizer fact promotion, T1/T2/T3 theorems, and 426/426 full-repo self-verification. |
| [Lean 4 Frontend & Native Prover (`dew lean`)](lean.md) | Direct-to-SSA/CIC Lean 4 compiler & verifier, `dew lake`, `.olean`/`.dewolean` v2 cache, 45 `stdlib/lean/` modules, and bidirectional Dew interop. |
| [Lean 4 to Dew Porting Guide](lean-to-dew.md) | Copy-paste idioms for translating Lean 4 definitions and proofs into native Dew contracts. |
| [Rust Frontend & Borrow Checker (`*.rs`)](rust.md) | Direct-to-SSA Rust compiler, Layer-20 SSA-tape NLL borrow checker, pure-Dew Cargo resolver (`--cargo`), `FeCtVm` `build.rs` & proc-macros, and 6-language `#repr(rust)` interop. |
| [Zig Frontend (`*.zig`)](zig.md) | Direct-to-SSA Zig 0.17.1 compiler, `FeCtVm` `comptime`, isolated per-allocator stack runtime (`zig_rt.dew`), `--zig-lib-dir`, and `#repr(zig)`. |
| [K1 Frontend (`*.k1`)](k1.md) | Direct-to-SSA K1 compiler on `fe_*`, `#repr(k1)`, `k1_rt.dew`, and zero-libc Linux `:posix-linux`. |
| [C99 Frontend & Pure-Dew libc (`dew cc`)](c99.md) | Direct-to-SSA C99 compiler (`dew cc`), streaming preprocessor, mixed `.c` + `.dew` builds, 27 bundled headers, 11 demand-resolved pure-Dew `libc_*` modules, and `--prove-c-ub`. |
| [CLI Specification](cli.md) | Canonical `dew` subcommands (`build`, `run`, `check`, `prove`, `cc`, `lean`, `lake`, `test`, `bench`, `fmt`, `debug`, `dump`), standalone binaries (`dewlink`, `dewtest`, `dewbench`, `dewfmt`, `dewbug`, `dewdis`, `dewpkg`), flags, exit codes, and `dew.json`/Cargo/Lake discovery. |
| [Self-Host Compiler Notes](self-host.md) | 140-file self-hosted compiler build, unified DewIR & `InstructionTape`, `native_bw_core.dew` 4-phase backward emitters, `VEC_PLAN`, IR verifier/fuzzers, release stripping, coverage summary, and fixed-point verification. |
| [IR SSA Tape Opcodes](ir-opcodes.md) | Authoritative SSA tape opcodes (`self_host/00_schema/ir_opcodes.dew`), parallel debug side-table, and `dew dump ir` disassembly format. |
| [Mid-End `VEC_PLAN` IR](internals/vec-plan-ir.md) | Unified `TargetProfile`-gated auto-vectorization DAG IR and 4-ISA lowering (`x86_64`, `aarch64`, `riscv64`, `wasm32`). |
| [Runtime Specification & Platform Contract](runtime.md) | `freestanding;` ABI, `dew.raw`/`dew.platform`/`dew.address`, atomics, per-hart scratch context, profile-configurable caps, OS syscall tables, scoped task executor, linking, target support matrix, and performance measurements. |
| [Native ABI Specification](native-abi.md) | Native scalar/aggregate layouts (`#repr(C\|packed\|transparent\|k1\|zig\|rust)`, `#align`), zero-niche `Option<T>`, ELF64 static sections, and bare-metal kernel profile (`--os=none --profile=kernel`). |
| [Memory Model Specification](memory-model.md) | Dual-layer checked vs. explicit `unsafe` native memory provenance, aliasing, initialization, and hardware atomic orderings. |
| [Bare-Metal Boot Shims](../boot/README.md) | Canonical RV64 OpenSBI S-mode boot/trap shim (`boot/rv64_sbi_entry.S`) and Sv39 Hello Kernel workflow. |
| [Binary Encoders](encoders.md) | Self-hosted x86-64, AArch64, RV64 (GC + Zba/Zbb + S-mode privileged + RVV 1.0), and Wasm encoders, LLVM MC verification, and reference tables. |
| [Compile-Time Baseline & Quadratic Audit](perf/compile-time-baseline.md) | `--time-passes` methodology, per-pass scaling measurements, and verified $O(N^2)$ elimination record. |
| [Tape Optimization TODO](tape-optimization-todo.md) | Active SSA-tape scaling blockers and high-impact benchmark passes (with parked ideas and completed audit history in [archive/tape-ideas.md](archive/tape-ideas.md)). |
| [Releasing Dewdrop](releasing.md) | Tag-triggered release pipeline, target archives, `@dewlang/cli` npm publishing, and VS Code VSIX publishing. |
| [Retained-Tape Scaling](retained-tape-scaling.md) | Wall-time and peak-RSS scaling benchmarks (up to 16,384 routines) and historical 40-file self-build timings. |
| [Stage 0 Contract](stage-0.md) | Historical hard-slice grammar, exact records/roots, and early compiler stage design. |
| [Checked Storage Layout](../runtime/checked/layout.md) | Byte-level layout of the checked runtime context, scratch slots, and arena. |
| [Compiler Host Layout](../runtime/driver/layout.md) | Driver state record, source windows, feature B-tree, and packed retained-tape format. |
| [Standard Library README](../stdlib/README.md) | Concise shelf overview and module verification commands in `stdlib/`. |
