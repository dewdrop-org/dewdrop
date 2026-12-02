# Dewdrop Documentation

Welcome to the documentation for **Dewdrop**, a self-hosted ahead-of-time (AOT) compiler for the **Dew** programming language.

Dew is a statically typed, memory-safe systems language designed for predictability, speed, and tiny resource footprints:

- **Direct-to-SSA compilation (no AST):** Dewdrop parses source directly into a packed, function-local SSA tape. The self-hosted compiler compiles its entire 35-file codebase in ~126 ms using under 2 MiB of peak RAM, reaching a byte-identical fixed point.
- **Checked memory without garbage collection:** Instead of a tracing GC or raw pointers, Dew uses activation-scoped scratch slots, generational checked handles (`Ref<T>`, `Ref<Array<T>>`), and bounded arenas. Stale references and out-of-bounds accesses deterministically trap (exit code `70`) rather than corrupting memory.
- **Native and WebAssembly targets:** Emit standalone, libc-free Linux executables (`x86_64`, `aarch64`, and `riscv64` via bootstrap), macOS and Windows binaries, or multi-memory WebAssembly modules for WASI Preview 1, WASI 0.2 sockets, and Facet 0.1.
- **Structured concurrency and SIMD:** Built-in lexically scoped `spawn`/`join` tasks with static once-only join verification, plus 128-bit SIMD vectors and optional FP16 arithmetic.
- **Self-hosted down to the runtime:** Both the compiler (`self_host/`) and its production runtime (`runtime/checked/` and `runtime/driver/`) are written in Dew itself.

---

## Choose Your Reading Path

### New to Dew?
Start here to install the toolchain, run your first program and tests, and learn the core language:

1. **[Getting Started](guide/01-getting-started.md)** — Build the self-hosted compiler, compile and run your first native and WebAssembly programs, organize multi-file packages, and run tests with `dew test`.
2. **[A Tour of Dew](guide/02-language-tour.md)** — Syntax, literals, strict typing (no implicit promotions), expressions, loops, opt-in recursion, `#feature` flags, and common pitfalls for newcomers.
3. **[Data Modeling, Generics & Pattern Matching](guide/03-types-and-patterns.md)** — Products (tuples), structs, algebraic enums, the built-in `Option`/`Result` prelude, recursive types, generics, exhaustive `match`, and `is` pattern tests.
4. **[Memory, Ownership, Arrays & Checked References](guide/04-memory-arrays-and-references.md)** — How Dew achieves memory safety without a GC: scratch slots, growable arrays, copy-by-value vs. `&` borrowing, generational handles, and strings.
5. **[Standard Library Handbook](guide/05-stdlib-handbook.md)** — Practical examples and signature reference for all 20 modules: numbers, arrays, sorting, bytes, buffers, hash maps/sets, deques, heaps, JSON, URLs, Base64/hex, files, clocks, TCP networking, HTTP/1.1, PRNG, and WASI/Facet bindings.

### Building Real Applications & Packages?
6. **[Testing, Targets, Linking & Foreign Functions](guide/06-testing-targets-and-ffi.md)** — Project test discovery, Wasmtime & Slipstream test runners, cross-compilation (`-Dtarget`, `-Dos`), linking native/WASI/Facet binaries, `extern` FFI blocks, and `dew.lock` package resolution.

### Going Deeper: Performance, Concurrency & Systems
7. **[Scoped Concurrency & SIMD Programming](guide/07-concurrency-and-simd.md)** — Parallel `spawn`/`join` tasks, static call-graph and join proofs, worker-pool tuning, 128-bit SIMD intrinsics, `-fp16` targets, and automatic compiler loop vectorization.
8. **[Freestanding Dew & Compiler Internals](guide/08-freestanding-and-internals.md)** — Writing `freestanding;` Dew with raw memory/atomics/platform bindings, how the AST-free retained-tape compiler works across its 35 files, self-hosting fixed points, and bootstrap vs. self-host differences.

### Need a Quick Lookup?
9. **[Quick Reference & Cheat Sheet](guide/09-cheat-sheet.md)** — Syntax, types, operator precedence, patterns, built-ins, compiler limits, and CLI flags on one scannable page.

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
| [Retained-Tape Scaling](retained-tape-scaling.md) | Wall-time and peak-RSS scaling benchmarks up to 16,384 routines. |
| [Stage 0 Contract](stage-0.md) | Historical hard-slice grammar, exact records/roots, and early compiler stage design. |
| [Checked Storage Layout](../runtime/checked/layout.md) | Byte-level layout of the 339 KiB checked runtime context, scratch slots, and arena. |
| [Compiler Host Layout](../runtime/driver/layout.md) | Driver state record, source windows, feature B-tree, and packed retained-tape format. |
| [Standard Library README](../stdlib/README.md) | Concise shelf overview and self-host parity notes in `stdlib/`. |
