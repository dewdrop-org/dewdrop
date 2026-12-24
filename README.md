<img src="assets/icon.svg" width="72" height="72" alt="Dewdrop logo">

# Dewdrop

Dewdrop is a fast, 100% self-hosted, **100% self-verified** direct-to-SSA systems programming language and AOT compiler targeting static native binaries (`x86_64`, `aarch64`, `riscv64`) and WebAssembly (`wasm32-wasi`, `wasm32-wasip2`, `wasm32-unknown`, `wasm32-js`) with deterministic region memory and zero garbage collection.

[Website](https://dewdrop.sh) · [Docs](https://docs.dewdrop.sh) · [Playground](https://dewdrop.sh/playground) · [Discord](https://discord.gg/8UC9CGxBQg) · [Ko-fi](https://ko-fi.com/jtenner)

## Highlights

- **100% self-verified codebase (`371/371` files under `--prove-strict`, `0` assumes):** Dewdrop formally verifies every single `.dew` file in its own compiler (`self_host/`, 100 files), checked runtime (`runtime/`, 88 files), standard library (`stdlib/`, 79 files), CLI/LSP toolchain (`tooling/`, 75 files), debugger (`dewbug/`, 16 files), and verification scripts (`scripts/dew/`, 13 files) using its own native `--prove-strict` engine—with **zero external proof assistants** (no Lean, no Z3), **138** in-Dew T1/T2/T3 language soundness lemmas, a strictly `K_CORE`-bound linear proof-tape kernel (`proof_check.dew`), and **25.8×–430.3×** lower verification latency than CBMC/Lean 4/Verus/Dafny.
- **Direct-to-SSA, no AST (Dew + C99):** Parses both Dew and C99 (`dew cc`) directly into a packed 7-word SSA tape with pure-SSA mid-end optimizations (`mem2reg`, inlining, `TargetProfile`-gated passes), unified 4-ISA `VEC_PLAN` auto-vectorization, and 4-phase backward native emitters across x86-64, AArch64, and RV64.
- **Four target ISAs, zero libc on Linux:** Static libc-free Linux executables (`x86_64` AVX2/FMA/BMI, `aarch64` 128-bit NEON, `riscv64` RV64GC + Zba/Zbb + optional `--rvv` RVV 1.0 + S-mode/OpenSBI bare-metal kernel support), native macOS/Windows binaries, pure-Dew `libc` for C99 (`dew cc`), and multi-memory WebAssembly (WASI Preview 1, adapter-free WASI 0.2, Facet 0.1, and `wasm32-js` ESM + `.d.ts`) with 128-bit Wasm SIMD and linear-scan local coalescing.
- **Checked memory & first-class formal verification:** Profile-configurable bounded activation scratch slots, generational handles (`&T`, `&Array<T>`), general `Array<T>` (including `Array<F64>`/`Array<F32>`, structs, enums, tuples, and struct-owned growable arrays), `local` file-private visibility, type-namespaced methods, lexically scoped `spawn`/`join` tasks, and opt-in `--prove` / `--prove-strict` formal verification with `K_CORE`-certified optimizer fact promotion.
- **100% compiled self-hosted toolchain:** Includes native compiled `dew` (with `dew cc` C99 compiler), `dewlink`, `dewtest`, `dewbench`, `dewfmt`, `dewbug`, `dewdis`, Linux `dewpkg`, and a Wasm-backed VS Code LSP (`editors/vscode/`).

## Quickstart

Install Dewdrop:

```sh
# macOS & Linux
curl -fsSL https://dewdrop.sh/install.sh | sh

# Windows (PowerShell)
irm https://dewdrop.sh/install.ps1 | iex

# Node.js >= 20 WebAssembly CLI
npm install -g @dewlang/cli

# mise
mise use -g github:jtenner/dewdrop
```

Write `hello.dew`:

```dew
fn answer(a: U32, b: U32) -> U32 {
    a + b
}

pub fn main() -> U32 {
    answer(20, 22)
}
```

Build, run, or compile to WebAssembly:

```sh
dew build -o hello hello.dew && ./hello   # exits with 42
dew run hello.dew                         # build + run in one step
dew prove --prove-strict hello.dew        # strictly verify formal contracts (0 assumes)
dew cc -O3 -o hello_c hello.c             # compile C99 direct-to-SSA with pure-Dew libc
dew compile --target=wasm32-wasi -o hello.wasm hello.dew
dew test hello.dew
```

To build from source, run `just self-host`. See [GETTING_STARTED.md](GETTING_STARTED.md), [CHANGELOG.md](CHANGELOG.md), [SECURITY.md](SECURITY.md), and [docs/README.md](docs/README.md) for more.

## Debugging

Dewdrop ships **`dewbug`** (`dewbug/`), a 100% self-hosted zero-libc Dew-native DAP debugger (`just dewbug`), integrated directly into the VS Code extension (`editors/vscode/`). See the [Debugging Guide](docs/debugging-guide.md) and [Debugging Architecture & Internals](docs/debugging-architecture.md).

## License

Dewdrop is licensed under the [MIT + NO CLAUDE License (MITNC-1.0)](LICENSE): MIT-style terms for everyone except Anthropic, PBC, which receives no rights to use, train on, evaluate on, or distribute this work.

[![License: MITNC-1.0](https://img.shields.io/badge/License-MITNC--1.0-red.svg)](https://github.com/the-shop/mitnc/blob/main/LICENSE)

If you fork or redistribute the Dewdrop compiler or toolchain, we appreciate (not required) a visible credit linking back to this repository:

```markdown
Built on [Dewdrop](https://github.com/jtenner/dewdrop) by Joshua Tenner.
```

See [encoder provenance and notices](docs/encoders.md#reference-tables-and-regeneration) for separately licensed third-party materials.
