<img src="assets/icon.svg" width="72" height="72" alt="Dewdrop logo">

# Dewdrop

Dewdrop is a fast, 100% self-hosted, **100% self-verified**, **zero-AST polyglot AOT compiler** for **Dew**, **C99**, **Rust**, **Zig**, **Lean 4**, and **K1**—lowering all six languages directly into a unified 8×32-bit SSA `InstructionTape` (DewIR) and targeting static zero-libc native binaries (`x86_64`, `aarch64`, `riscv64`) and WebAssembly (`wasm32-wasi`, `wasm32-wasip2`, `wasm32-unknown`, `wasm32-js`) with deterministic region memory and zero garbage collection.

[Website](https://dewdrop.sh) · [Docs](https://docs.dewdrop.sh) · [Playground](https://dewdrop.sh/playground) · [Discord](https://discord.gg/8UC9CGxBQg) · [Ko-fi](https://ko-fi.com/jtenner)

## Highlights

- **Six zero-AST frontends on one unified DewIR compiler (no AST, no LLVM):** Compiles **Dew** (`.dew`), **C99** (`.c` via `dew cc`), **Rust** (`.rs` + `--cargo Cargo.toml`), **Zig 0.17.1** (`.zig`), **Lean 4** (`.lean` via `dew lean` / `dew lake`), and **K1** (`.k1`) directly into strongly-typed 8×32-bit `InstructionTape` SSA rows over a shared Layer-10 `fe_*` substrate and `FeCtVm` comptime VM, linking all six languages together with universal `#repr(rust)` / `#repr(zig)` / `#repr(k1)` / `#repr(C)` ABI parity into a single zero-libc binary.
- **Real-world Rust & Zig compatibility (top 500 libraries each):**
  - **[Rust](docs/rust.md):** Native zero-AST Rust frontend with a Layer-20 SSA-tape non-lexical lifetime (NLL) borrow checker (`borrow_check.dew`), pure-Dew Cargo/workspace resolver (`--cargo`), `FeCtVm`-interpreted `build.rs` and `proc-macro` crates, multi-arm `macro_rules!`, polyglot `dew test` (`#[test]`), and zero-libc `stdlib/rust_rt.dew`—**compiling and testing the top 500 Rust libraries cleanly**.
  - **[Zig](docs/zig.md):** Native zero-AST Zig 0.17.1 frontend with `FeCtVm` `comptime` generics/reflection, `@import`/`@embedFile`/`.zon`, isolated per-allocator stacks (`stdlib/zig_rt.dew`), and polyglot `dew test`—passing **115/115 upstream Zig 0.17.1 behavior tests**, **16/16 Zig benchmark suites**, and **compiling and testing the top 500 Zig libraries cleanly**.
  - **[Lean 4](docs/lean.md) & [K1](docs/k1.md) & [C99](docs/c99.md):** Full native Lean 4 compatibility (CIC kernel, elaborator, tabled SLG typeclasses, proof-term tactics, `MetaM`/`Qq`, `dew lake`, native `.olean`/`.dewolean` v2, 45 `stdlib/lean/` modules, 60-proof corpus); K1 passing 84/84 `suite1` + 20/20 stdlib; and C99 (`dew cc`) with streaming preprocessor, 27 bundled headers, 11 pure-Dew `libc_*` modules, and `--prove-c-ub` CBMC-style UB proofs.
- **100% self-verified codebase (`426/426` `.dew` files under `--prove-strict`, `0` assumes):** Formally verifies every single `.dew` file across the compiler (`self_host/`, 140 files), checked runtime (`runtime/`, 88 files), standard library (`stdlib/`, 90 modules), CLI/LSP toolchain (`tooling/`, 78 files), debugger (`dewbug/`, 16 files), and verification scripts (`scripts/dew/`, 14 files) natively via `--prove-strict` with **zero external proof assistants**. On the 18-case formal verification benchmark suite ([`benchmarks/formal/RESULTS.md`](benchmarks/formal/RESULTS.md)), Dewdrop (`--prove-only`) is **17.0×–349.2× faster** than Doppio (`17.0×`), CBMC (`24.6×`), **Rocq 9.3.0** (`39.9×`), `bee-lean` (`53.5×`), CleverLang (`62.8×`), Lean 4 (`83.9×`), `slean` (`115.8×`), Verus (`278.7×`), and Dafny (`349.2×`) at ~3.7–4.4 MiB peak RSS.
- **Four target ISAs, fast codegen, tiny footprint:** Unified `InstructionTape` + `ir_legalize.dew` + `native_bw_core.dew` 4-phase backward emitters and 4-ISA `VEC_PLAN` auto-vectorization targeting static libc-free Linux (`x86_64` AVX2/FMA/BMI, `aarch64` 128-bit NEON, `riscv64` RV64GC + Zba/Zbb + optional `--rvv` RVV 1.0 + S-mode/OpenSBI kernels), native macOS/Windows, and multi-memory WebAssembly (WASI Preview 1, adapter-free WASI 0.2, Facet 0.1, `wasm32-js` ESM + `.d.ts`) with Wasm32 tail calls and 128-bit Wasm SIMD. Recent v0.8.0 compiler sweeps cut **compile peak RSS by -28%** (on top of -13.2% from `InstructionTape`), sped up **`--prove-strict` proofs by 2.3×**, and sped up **Wasm32 execution by 1.53×**.
- **100% compiled self-hosted toolchain:** Native compiled `dew` (including `dew cc`, `dew lean`, `dew lake`, `dew prove`, and polyglot `dew test`), `dewlink`, `dewtest`, `dewbench`, `dewfmt`, `dewbug`, `dewdis`, Linux `dewpkg`, and a Wasm-backed VS Code LSP + Proof Infoview (`editors/vscode/`).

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

The shell and PowerShell installers automatically link the bundled
[Dew language skill](skills/dewdrop-language/SKILL.md) into the personal
skill directories of detected clients. Links follow Dewdrop upgrades.
Existing skill files and links are left alone.

| Client | Personal skill directory |
| --- | --- |
| Codex | `~/.agents/skills` and an existing Codex home’s `skills` directory (`CODEX_HOME` or `~/.codex`) |
| Antigravity app and CLI | `~/.gemini/config/skills`, plus `~/.gemini/antigravity/skills` for legacy profiles |
| Claude Code | `~/.claude/skills` or `$CLAUDE_CONFIG_DIR/skills` |

To skip registration, set `DEW_NO_SKILLS=1` or pass `--no-skills` to the
shell installer or `-NoSkills` to PowerShell. The skill remains available
under `skills/dewdrop-language` in the installation. Direct archive extraction,
`just install` and npm include the files without modifying agent profiles.

Write `hello.dew`:

```dew
fn answer(a: U32, b: U32) -> U32 {
    a + b
}

pub fn main() -> U32 {
    answer(20, 22)
}
```

Build, run, verify, or compile across all six frontends:

```sh
dew build -o hello hello.dew && ./hello    # native static zero-libc binary (exits 42)
dew run hello.dew                          # build + run in one step (auto-resolves stdlib)
dew prove --prove-strict hello.dew         # strictly verify formal contracts (0 assumes)
dew run main.rs                            # compile & run Rust with SSA-tape borrow checking
dew test --cargo Cargo.toml                # resolve Cargo crate/workspace & run #[test] suite
dew run main.zig                           # compile & run Zig 0.17.1 with comptime & isolated allocators
dew test main.zig                          # run Zig `test` blocks natively or on Wasm32
dew cc -O3 -o hello_c hello.c              # compile C99 direct-to-SSA with pure-Dew libc
dew lean --prove-strict proofs.lean        # verify Lean 4 proofs natively (or `dew lake build`)
dew run app.k1                             # compile & run K1 direct-to-SSA
dew compile --target=wasm32-wasi -o hello.wasm hello.dew
dew test hello.dew
```

To build from source, run `just self-host`. See [GETTING_STARTED.md](GETTING_STARTED.md), [CHANGELOG.md](CHANGELOG.md), [SECURITY.md](SECURITY.md), and [docs/README.md](docs/README.md) for more.

## Debugging

Dewdrop ships **`dewbug`** (`dewbug/`), a 100% self-hosted zero-libc Dew-native DAP debugger (`just dewbug`), integrated directly into the VS Code extension (`editors/vscode/`). See the [Debugging Guide](docs/debugging-guide.md) and [Debugging Architecture & Internals](docs/debugging-architecture.md).

## License

Dewdrop is licensed under the [MIT License](LICENSE).

If you fork or redistribute the Dewdrop compiler or toolchain, we appreciate (not required) a visible credit linking back to this repository:

```markdown
Built on [Dewdrop](https://github.com/jtenner/dewdrop) by Joshua Tenner.
```

See [encoder provenance and notices](docs/encoders.md#reference-tables-and-regeneration) for separately licensed third-party materials.
