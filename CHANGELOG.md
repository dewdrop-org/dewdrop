# Changelog

All notable changes to Dewdrop are documented in this file.

Dewdrop follows `0.x` pre-1.0 versioning: minor releases (`0.x.0`) may refine syntax, standard library APIs, and CLI ergonomics while we stabilize toward `1.0.0`.

---

## [Unreleased]

Major language ergonomics, standard library expansion, cross-platform parity, and backend optimization updates since `v0.2.0`.

### Highlights

- **Type-namespaced functions & value/ref method aliasing**: Declare methods directly in a type's namespace (`fn Type::name<t>(...) -> Ret`) and call them via `Type::name(...)` or dot syntax `val.name(...)` with automatic `T` ↔ `Ref<T>` receiver aliasing (owned `Array<T>` auto-borrows to `Ref<Array<T>>`, borrowed `Ref<Array<T>>` opens to `Array<T>`, `Ref<T>` dereferences to `T`). Added type-namespaced methods across 39 standard library modules.
- **General `Array<T>` element types, struct-owned growable arrays & 256 scratch slots**: `Array<T>` now holds fixed-layout structs, enums, and tuples alongside scalars and strings; structs can own one or more growable `Array<T>` fields with deep copy/replace semantics; `for item in array` / `for (a, b) in pairs` iteration works natively in the self-hosted compiler; activation scratch ceiling raised from 80 to 256 slots.
- **`dew.json` & automatic standard library resolution**: `dew` scans source files against `stdlib/manifest.json` (and reads `"stdlib"` in `dew.json`) to pull in required stdlib modules and transitive dependencies automatically—no manual `stdlib/*.dew` CLI arguments needed (`--no-auto-stdlib` to opt out).
- **Standard library expansion (46 → 58 modules) & SWAR/SIMD performance**:
  - New modules: `yaml.dew` (YAML 1.2), `toml.dew` (TOML 1.0), `crypto.dew` (streaming SHA-256/SHA-512, AVX2 BLAKE3, HKDF, PBKDF2, HMAC), `compress.dew` (DEFLATE/zlib/gzip), `csv.dew`, `glob.dew`, `semver.dew`, `uuid.dew`, `utf8.dew`, `strlist.dew`, `math.dew` (table-driven transcendentals, Payne-Hanek trig, strict ULP accuracy gate), and `platform.dew`, plus `SpinLock`, `RwSpinLock`, `Once`, `WaitGroup`, `SpscRing` in `atomic.dew` and opaque FS/net/TLS/collection handles.
  - Packed 1-byte `Array<U8>` storage with 64-byte aligned base + 64-byte zeroed slack, freestanding SWAR/SIMD bulk byte & UTF-8 kernels, Eisel-Lemire/Ryu exact float parsing & formatting, on-demand runtime linking, and executable dead-function elimination (DCE).
- **AArch64 & RV64 optimizer parity + NEON/RVV auto-vectorization**: Unlocked full SSA, guard, inline, loop, and liveness passes on AArch64 and RV64, added 128-bit NEON loop auto-vectorization on AArch64 and opt-in VLEN-agnostic RVV 1.0 loop auto-vectorization on RV64 (`-Drvv=true`; default RV64GC stays scalar).
- **Native macOS & Windows stdlib parity**: Full native console streams, filesystem, clocks, args/env, process spawning, and IPv4/IPv6 TCP/UDP/DNS networking backends on macOS and Windows (with on-demand `ws2_32.dll` linking on Windows).
- **Codebase reliability audit**: Resolved 105 bugs across the compiler frontend, SSA/vectorizers, runtime, stdlib, tooling, `dewbug`, and VS Code extension.

---

## [0.2.0] — 2026-12-10

Major compiler performance, self-hosting purity, and developer experience release.

### Highlights

- **Faster x86-64 codegen (`0.81×` overall / `0.97×` optimized vs Clang 23)**: Expanded SSA tape fact recovery, bounds-check elimination, branch fusion, AVX2 loop auto-vectorization, and instruction scheduling across 99 checksum-verified benchmarks (50/99 wins vs Clang 23, 49 vs Rust, 55 vs Zig, 73 vs Goose).
- **4× faster release compilation (`11.4 ms` median suite build)**: Deterministic parallel native function emission, fast-gated vectorizers, hash-indexed CSE/BCE passes, and native `dewlink` linking (`5.1 MiB` median peak RSS; full 57-file, 108k-line self-host rebuild in `440.9 ms` / `26.1 MiB` RSS).
- **100% self-hosted bootstrap**: Retired the legacy Goose Stage-0 bootstrap (`compiler/`) from `master`; CI and `just self-host` now bootstrap directly from published Dewdrop releases.
- **Architectural consolidation (-5,421 LOC)**: Shared metadata and runtime manifests across the compiler, freestanding runtime, driver, CLI tooling, VS Code LSP, and `dewbug`.
- **Tooling, VS Code & Website**:
  - `dewdis`: skip trailing inter-function `int3` alignment padding on x86-64.
  - VS Code extension renamed to `dewdrop.dewdrop-lang` with Open VSX publishing support.
  - Interactive benchmark visualizer (`All` / `Idiomatic` / `Optimized` / `Build & RSS`), streamlined website copy, and upgraded browser playground with Hello, World and built-in UTF-8 I/O helpers.

---

## [0.1.0] — 2026-12-08

First public release of the self-hosted **Dewdrop** AOT compiler, checked freestanding runtime, standard library, and developer toolchain.

### Highlights

- **Self-hosted direct-to-SSA compiler (`dewdrop`)**: Compiles Dew directly into a compact function-local SSA tape with byte-identical fixed-point self-rebuild parity across native and Wasmtime hosts, including first-parameter method calls and next-line dot chains.
- **Native & WebAssembly targets**:
  - Static zero-libc native binaries on Linux (`x86_64` with AVX2/FMA/BMI v3 default, `aarch64`, `riscv64`), plus macOS (`aarch64`, `x86_64`) and Windows (`x86_64`).
  - WebAssembly targets: `wasm32-wasi` (Preview 1 & WASI 0.2 components), `wasm32-unknown`, and `wasm32-js` (ESM + TypeScript `.d.ts` bundles).
- **Checked, deterministic region memory (no GC)**:
  - Bounded activation scratch slots, immutable recursive arena, generational checked `Ref<T>` / `Ref<Array<T>>` handles, opt-in `recursive fn` depth limits, and lexically scoped `spawn`/`join` tasks with deterministic traps.
  - Lean 4 formal verification suite (`proofs/`) covering compiler and runtime soundness invariants.
- **Standard library (46 modules)**: Console I/O (`write`, `write_ln`, `write_err`, `write_err_ln`, `read_in`), cross-target CLI `args` (Linux & WASI) + declarative flag parser (`stdlib/flags.dew`, dogfooded by `dewdis`), collections, byte/string/UTF-8 utilities, streams, synchronous FS, IPv4/IPv6 TCP & UDP sockets, host TLS, JSON, HTTP, crypto/hashing, math/SIMD, WASI helpers, and freestanding intrinsics.
- **Self-hosted developer tooling**:
  - `dew`, `dewlink`, `dewtest`, `dewbench`, `dewfmt`, `dewbug` (DAP debugger), `dewdis` (pure-Dew `.wasm` / ELF64 disassembler), and `dewpkg` (Linux package installer).
  - `@dewlang/cli` zero-dependency WebAssembly CLI & Node.js ESM/TS API.
  - Self-contained VS Code / Cursor / VSCodium extension (`dewdrop-vscode.vsix`) bundling LSP 3.17 (`dew-language.wasm`), `dewdrop.wasm`, `dewbug.wasm`, TextMate grammar, and snippets.
- **Multi-platform release distribution**:
  - Prebuilt archives for `linux-x86_64`, `linux-aarch64`, `linux-riscv64`, `macos-aarch64`, `macos-x86_64`, `windows-x86_64`, `wasm32-wasi`, `wasm32-js`, and `dewdrop-vscode.vsix`, each with `.sha256` sidecars and a unified `SHA256SUMS.txt`.
  - Hosted installers at `https://dewdrop.sh/install.sh` and `https://dewdrop.sh/install.ps1`, plus `mise use -g github:jtenner/dewdrop`.

### Known `0.1.0` Platform Notes

- **Linux (`x86_64`, `aarch64`, `riscv64`)**: Core tools (`dewdrop`, `dew`, `dewlink`, `dewfmt`, `dewtest`, `dewbench`, `dewdis`, `dewbug`) are static zero-libc executables. `dewpkg` is Linux-only (`x86_64` / `aarch64`) and dynamically links host OpenSSL (`libssl`).
- **macOS (`aarch64`, `x86_64`)**: Ships native `dewdrop` and `dewbug` alongside the Python `dew` wrapper and bundled Wasm formatter/LSP. Binaries are currently unsigned/unnotarized; if downloaded via a browser instead of `install.sh`, clear quarantine with `xattr -dr com.apple.quarantine dewdrop-macos-*`.
- **Windows (`x86_64`)**: Ships native `dewdrop.exe` and `dewbug.exe` alongside `dew.cmd` (Python wrapper) and bundled Wasm formatter/LSP.
