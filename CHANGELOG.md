# Changelog

All notable changes to Dewdrop are documented in this file.

Dewdrop follows `0.x` pre-1.0 versioning: minor releases (`0.x.0`) may refine syntax, standard library APIs, and CLI ergonomics while we stabilize toward `1.0.0`.

---

## [0.1.0] — Unreleased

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
