# Dewdrop Command-Line Interface Specification

This document defines the canonical CLI contract for `dew`, the standalone tool binaries (`dewlink`, `dewfmt`, `dewbug`, `dewtest`, `dewbench`, `dewdis`, `dewpkg`), and the underlying self-hosted compiler binary `dewdrop-dew`.

### Standalone Tool Binaries

Running `just tools` produces compact, static binaries in `build/` (and in Linux release archives)—all zero-libc except `dewpkg`, which links host OpenSSL for HTTPS downloads—that can be invoked either directly or through `dew <subcommand>`:

| Binary | Subcommand | Role |
| --- | --- | --- |
| `dew` | `dew ...` | Front-end driver (`build`, `run`, `compile`, `check`, `prove`, `cc`, `lean`, `lake`, `dump ir`, `self-host`, `stage-artifacts`, `resolve-stdlib`, `help`, `--version`) and subcommand dispatcher. |
| `dewlink` | `dew link` / `dew debug --bundle` | Native ELF64/DWARF5 (including bare-metal `--os none`), macOS/Windows (including on-demand `ws2_32.dll`), WASI/Facet, and `wasm32-js` linker with on-demand runtime linking, executable dead-function elimination (DCE), and `--strip`. |
| `dewfmt` | `dew fmt` | Zero-AST streaming source formatter (`--check`, `--stdout`, `-w`, `--indent N`, `-` stdin). |
| `dewbug` | `dew debug` | 100% self-hosted native & DAP debugger. |
| `dewtest` | `dew test` | Test discovery, execution runner, layer verifier (`check-layers` / `layers`), and self-host rebuild/parity verifier (`self-host-native`, `self-host-wasm`, `self-host-matrix`). |
| `dewbench` | `dew bench` | Benchmark runner and baseline comparator. |
| `dewdis` | *(standalone)* | Self-hosted disassembler for compiled `.wasm` modules (WAT) and native ELF `.o` objects (`x86_64`, `aarch64`, `riscv64`). |
| `dewpkg` | `dew install` | Package installer, capsule packer, and deterministic `dew.lock` resolver (Linux; links host OpenSSL). |

*(Additional developer fuzzers `build/dewfuzz` and `build/dewtapefuzz` are built with `just dewfuzz` and `just dewtapefuzz`.)*

> **Desktop platforms (macOS & Windows):** Release archives ship 100% compiled native Dew binaries (`dewdrop`, `dew`, `dewlink`, `dewfmt`, `dewbug`, `dewtest`, `dewbench`, `dewdis`; `.exe` on Windows) with full native stdlib runtime parity for console I/O, filesystem, clocks, args/env, processes, and IPv4/IPv6 TCP/UDP networking—no Python or Node.js wrapper required.

---

## 1. Subcommands

| Command | Summary |
| --- | --- |
| `dew build [OPTIONS] [SOURCE ...]` | Compile and link an executable, native object (`--emit-obj`), WASI module (`wasm32-wasi` / `wasm32-wasip2`), bare Wasm (`wasm32-unknown`), or `wasm32-js` ESM + `.d.ts` bundle. Auto-detects `.dew`, `.c`, `.rs` (plus `--cargo Cargo.toml`), `.zig` (plus `--zig-lib-dir`), `.lean` (plus `--lean-path`), and `.k1` inputs—and links mixed multi-language units + positional `.o`/`.a` archives into one binary; supports `--strip`, `--tune-loop-alignment`, and `--training-arg ARG` (Linux x86-64 release). |
| `dew run [OPTIONS] [SOURCE ...] [-- ARGS...]` | Compile and link into a content-addressed cache (`--no-cache` to bypass; skipped automatically for `.c` inputs) and execute immediately, forwarding arguments after `--` (supports `#!/usr/bin/env -S dew run` and all six frontends `.dew`/`.c`/`.rs`/`.zig`/`.lean`/`.k1`). |
| `dew compile [OPTIONS] [SOURCE ...]` | Compile source(s) (`.dew`, `.c`, `.rs`, `.zig`, `.lean`, `.k1`, or mixed) to a raw ELF object or raw Wasm module (stdout by default, or `-o PATH`). |
| `dew check [OPTIONS] [SOURCE ...]` | Type-check, borrow-check (`.rs`), and analyze source(s) across all six frontends without emitting an output artifact (add `--prove` or `--prove-strict` to run formal verification). |
| `dew prove [OPTIONS] [SOURCE ...]` | Run standalone formal verification (`--prove-only`, zero emitted bytes) across `.dew`, `.c` (`--prove-c-ub`, `--cprover-compat`), and `.lean` inputs (supports `--prove-strict`, `--prove-report json\|PATH`, `--proof-fuel N`). |
| `dew cc [CC OPTIONS] [SOURCE ...]` | Compile and link C99 source(s) direct-to-SSA with the streaming preprocessor (`c_pp.dew`) and demand-resolved pure-Dew `libc_*` modules (`-E`, `-c`, `-O0..-O3`, `-g`, `-I`, `-D`, `-U`, `-ffreestanding`, `--target`, `--os`, `--verify-ir`, `--prove`, `--prove-only`, `--prove-strict`, `--prove-c-ub`, `--cprover-compat`, `-o`; see [docs/c99.md](c99.md)). |
| `dew lean [OPTIONS] [SOURCE ...]` | Verify (`--check` / default without `-o`) or compile (`-o OUTPUT`, `--emit-obj`) native Lean 4 `.lean` sources and mixed `.lean` + `.dew` units with automatic `import` resolution (`--lean-path DIR`, `-I DIR`, bundled `stdlib/lean/`, optional `DEW_LEAN_CACHE_DIR` `.dewolean` caching; see [docs/lean.md](lean.md)). |
| `dew lake [build\|check\|run\|olean] [--prove-strict] [--compiler PATH] [DIR]` | Pure-Dew Lake workspace driver discovering `lakefile.toml` / `lakefile.lean`, verifying the module graph under `--prove-only --prove-strict`, writing native `.olean` + `.dewolean` v3 artifacts under `.lake/build/lib/lean`, and auditing upstream Lean 4 `.olean` trees (`olean`) with zero external `lake` binary (see [docs/lean.md](lean.md)). |
| `dew test [OPTIONS] [SOURCE ...]` | Polyglot test runner: discover, compile, link, and execute Dew `test "..." { ... }`, Rust `#[test]` (standalone `.rs` or `--cargo Cargo.toml` with `[dev-dependencies]`), Zig `test "..." { ... }`, and K1 test cases across native, QEMU, and Wasmtime/WASI targets. |
| `dew bench [OPTIONS] [SOURCE ...]` | Discover, compile, link, and statistically measure `bench "..." { ... }` cases (`--samples N`, `--sample-ms MS`, `--warmup-ms MS`, `--compare FILE`, `--save PATH`). |
| `dew fmt [OPTIONS] [FILE ...]` | Format Dew source files using the zero-AST streaming formatter (`--check`, `--stdout`, `-w`, `--indent N`, or `-` for stdin). |
| `dew dump ir [OPTIONS] [SOURCE ...]` | Print the retained SSA IR tape (stdout by default, or `-o PATH` / `--file PATH`; supports `--no-optimize`, `--guards`, `--test`, `--bench`). |
| `dew link [OPTIONS] OBJECT [OBJECT ...] -o OUTPUT` | Link one or more pre-compiled Dew `.o` or `.wasm` artifacts using the native, bare-metal, WASI, or Wasm-JS linker (`--strip`, `--runtime-target`, `--clang`, `--lld`, `--nm`, `--dsymutil`, `--llvm-dlltool`, `--root`, `--translate-asm`). |
| `dew debug [OPTIONS] ...` | Launch `dewbug` or build a Linux split-symbol debug bundle (`--bundle`). |
| `dew install [PACKAGE ...]` | Install and lock `dew.json` package dependencies (dispatches to `dewpkg install`). |
| `dew self-host PLATFORM OUTPUT [OPTIONS]` | Build the self-hosted compiler executable for `linux-{x86_64,aarch64,riscv64}`, `macos-{aarch64,x86_64}`, or `windows-x86_64` (`--compiler`, `--opt`, `--debug-info`, `--debug-runtime`, `--debug-prefix-map`, `--macos-sdk`, `--clang`, `--lld`, `--llvm-dlltool`, `--emit-macos-objects`). |
| `dew stage-artifacts [OPTIONS]` | Stage cross-platform self-host parity fixtures and artifacts (`--compiler`, `--fixtures`, `--artifacts`, `--probe-dir`, `--platform`, `--jobs`). |
| `dew resolve-stdlib [OPTIONS] [SOURCE ...]` | Print the auto-resolved `stdlib/*.dew` module paths for the supplied sources (`--discovered`, `--no-auto-stdlib`). |
| `dew help [SUBCOMMAND]` | Show top-level or subcommand usage. |
| `dew --version` / `-V` | Print the Dewdrop version string. |

**Backwards-compatible bare invocation:**
`dew [COMPILER OPTIONS] [SOURCE ...]` (when the first argument is not a known
subcommand) behaves as `dew compile` and writes the raw compiled artifact to
stdout.

---

## 2. Exit Codes

| Code | Meaning |
| --- | --- |
| `0` | Success (all compilations/tests/checks passed). |
| `1` | Build, compile, link, test, or runtime execution failure. |
| `2` | CLI usage error or driver I/O failure. |
| `4` | Formal verification failure under `--prove` or `--prove-strict` (aborts before code emission; see [docs/formal-verification.md](formal-verification.md)). |
| `70` | Deterministic checked-runtime trap in an executed Dew program. |

---

## 3. Shared Flag Groups

All applicable subcommands accept flags in any position relative to source
arguments (`--` ends option parsing).

### 3.1 Target, OS, Runner, Profile, and Codegen Flags

All flags that change compiler targeting, ISA codegen, runtime capacities, or compiler diagnostics are first-class `--` flags (shared consistently across `dew`, `dewdrop-dew`, and `dewlink`):

| Flag | Values / Aliases | Applies to |
| --- | --- | --- |
| `--target <T>` | `x86_64`, `aarch64`, `riscv64`, `wasm32-wasi`, `wasm32-wasip2`, `wasm32-unknown`, `wasm32-js` (plus `-fp16` suffixes). Aliases: `wasm-js` → `wasm32-js`, `wasm-wasi` → `wasm32-wasi`, `wasi2` / `wasm-wasip2` → `wasm32-wasip2`. | `build`, `run`, `compile`, `check`, `test`, `bench`, `dump`, `link`, `dewdrop-dew` |
| `--os <OS>` | `linux`, `macos`, `windows`, `wasi`, `facet`, `js`, `none`, `unknown`. | `build`, `run`, `compile`, `check`, `test`, `bench`, `dump`, `link`, `dewdrop-dew` |
| `--cpu <LEVEL>` | `x86-64-v3` *(default on `x86_64`, AVX2/BMI2/FMA; disabled under `--profile kernel` or `--no-simd`)*, `x86-64-v2` (SSE4.2/POPCNT), or `x86-64-v1` / `x86-64` / `baseline` (SSE2 baseline). Select the x86-64 microarchitecture level. | All compiler subcommands + `dewdrop-dew` |
| `--runner <R>` | `native`, `wasmtime`, `slipstream`, `qemu-<arch>`. | `run`, `test`, `bench` |
| `--profile <P>` | `checked` *(default)*, `compact`, `large`, `kernel`. Sets default bounded capacities (`compact`: 64 scratch/recur; `large`: 1024 spec/scratch/recur; `kernel`: bare-metal freestanding profile, implies `--no-simd`). | All compiler subcommands + `dewlink` + `dewdrop-dew` |
| `--max-specializations <N>` | `1..65536` (default `256`, or `1024` under `--profile large`). | All compiler subcommands + `dewdrop-dew` |
| `--max-scratch-slots <N>` | `1..4096` (default `256`, `64` under `compact`, `1024` under `large`). | All compiler subcommands + `dewlink` + `dewdrop-dew` |
| `--max-recursion-depth <N>` | `1..65536` (default `256`, `64` under `compact`, `1024` under `large`). | All compiler subcommands + `dewlink` + `dewdrop-dew` |
| `--per-hart <REG>` | `none`, `tp`, `sscratch`, `gs`, `fs`, `tpidr_el0`, `tpidr_el1`, `hook`. Select freestanding per-hart scratch anchor register. | All compiler subcommands + `dewdrop-dew` |
| `--no-simd` | Disable SIMD auto-vectorization (and set built-in `#feature(no_simd)`). | All compiler subcommands + `dewdrop-dew` |
| `--rvv` | Enable VLEN-agnostic RVV 1.0 auto-vectorization on `riscv64` (default `riscv64` emits zero RVV instructions). | All compiler subcommands + `dewdrop-dew` |
| `--no-zba`, `--no-zbb` | Disable `riscv64` Zba / Zbb bitmanip instructions (enabled by default for StarFive JH7110 / RVA22) to target pure RV64GC. | All compiler subcommands + `dewdrop-dew` |
| `--verify-clobber` | Run native register-clobber verifier checks during codegen. | All compiler subcommands + `dewdrop-dew` |
| `--validate-passes` | Run pass-level translation validation checks during mid-end optimization. | All compiler subcommands + `dew cc` + `dewdrop-dew` |
| `--warn-spills` | Emit register-spill and hot-loop pressure diagnostics. | All compiler subcommands + `dewdrop-dew` |
| `--warn-loop-alloc` | Warn on loops whose scratch allocations cannot be automatically reclaimed per iteration. | All compiler subcommands + `dewdrop-dew` |
| `--warn-unused` | Warn on unused private functions, unused private constants, unused local variables, and (with `--prove`) unused proof items (`spec fn`, `spec enum`, and local proof binders); prefix identifiers with `_` to suppress. | All compiler subcommands + `dewdrop-dew` |
| `--align-loops[=auto\|off]` | Enable (`--align-loops` / `--align-loops=auto`) or disable (`--align-loops=off`) automatic x86-64 loop alignment. | All compiler subcommands + `dewdrop-dew` |
| `--no-lifetime-window` | Disable lifetime-window block scheduling. | All compiler subcommands + `dewdrop-dew` |
| `--no-vectors` | Disable SIMD byte-scanner paths in the linked Dew checked runtime. | `build`, `run`, `test`, `bench`, `link` |

### 3.1b Feature Flags (`-F`) and Compile-Time Constants (`-D`)

`-F` and `-D` are strictly separated from compiler-behavior flags and from each other:

| Flag | Syntax & Semantics | Applies to |
| --- | --- | --- |
| `-F NAME[=VALUE]` / `-FNAME[=VALUE]` | Define a typed compile-time `#feature(...)` flag (hyphens in `NAME` normalize to `_`, so `-Ffoo-bar` is queried as `foo_bar`). Value typing: bare `-Ffoo-bar` → `Bool` (`true`); `-Ffoo-bar=true` / `false` → `Bool`; signed 64-bit decimal integer (e.g. `-Ffoo-bar=1`, `-Ffoo-bar=-5`) → `I64`; any other value (e.g. `-Ffoo-bar=baz`, `-Fempty=`) → `String`. Built-in read-only compiler facts (`target`, `os`, `profile`, `per_hart`, `custom_caps`) cannot be overridden via `-F`. | All compiler subcommands + `dewdrop-dew` |
| `-D NAME[=VALUE]` / `-DNAME[=VALUE]` | Define a developer-visible compile-time global `const` binding exposed directly in Dew code (including `freestanding;` units). Literals are typed automatically (`42` → `I32`, `42u32` → `U32`, `-7i64` → `I64`, `0xFFu32` → `U32`, `3.14` → `F64`, `3.14f32` → `F32`, `true`/`false` → `Bool`, `"42"` or bare words like `hello` / `0.3.1` → `String`; bare `-D NAME` defaults to `I32` `1`). Legacy targeting/compiler keys (`-Dtarget=...`, `-Dos=...`, `-Dprofile=...`, etc.) are rejected with exit `2`. Under `dew cc`, `-D` (alongside `-U` and `-I`) is forwarded to the streaming C99 preprocessor (`tooling/common/c_pp.dew`). | All compiler subcommands + `dew cc` + `dewdrop-dew` |

### 3.2 Output

| Flag | Meaning |
| --- | --- |
| `-o PATH` / `--output PATH` | Output file path (or stem for `wasm32-js`). `-o -` writes to stdout where supported. |
| `--stdout` | Write output to stdout (`fmt`, `dump ir`). |
| `--file PATH` | Alias for `-o PATH` in `dew dump ir`. |
| `--save PATH` | Save JSON benchmark baseline (`dew bench`; `-o PATH` is an alias when `--json` is not redirected). |

### 3.3 Compiler, Optimization, and Debug

| Flag | Meaning |
| --- | --- |
| `--opt <MODE>` | `release` (default) or `debug`. |
| `--no-optimize` | Disable post-lowering SSA optimization passes (equivalent to `--opt=debug` in `dewdrop-dew`). |
| `-g` | Enable full debug info (alias for `--debug-info=full`; conflicts with `--debug-info=none` or `--debug-info=line`). |
| `--debug-info <MODE>` | `none`, `line`, or `full`. |
| `--debug-runtime <MODE>` | `off` or `inspect`. |
| `--debug-prefix-map OLD=NEW` | Remap source paths recorded in debug info (repeatable). |
| `--module NAME FILE` | Associate a source file with an external module namespace (repeatable). In `dewdrop-dew`, `--module NAME` / `--module=NAME` sets the active namespace for following files. |
| `--compiler PATH` | Override the `dewdrop-dew` compiler binary path. |
| `--no-auto-stdlib` | Disable automatic symbol-based standard library module resolution (supported across `build`, `run`, `compile`, `check`, `test`, `bench`, and `dump ir`). |
| `--verify-ir` | Run the SSA IR invariant verifier (`self_host/00_schema/verify_ir.dew`) at key pipeline boundaries (`build`, `run`, `compile`, `check`, `test`, `bench`, `dump ir`, and `dewdrop-dew`). |
| `--verify-after-each-pass` | Run the SSA IR invariant verifier after every individual mid-end/planning pass. |
| `--prove` | Execute Dew formal verification proofs via the pre-emission proof tape, trusted linear checker (`proof_check.dew`), and sandboxed W^X native proof JIT (`proof_jit.dew` on Linux hosts), then promote verified facts downstream to the optimizer (`build`, `run`, `compile`, `check`, `test`, `bench`, `dump ir`, and `dewdrop-dew`; see [docs/formal-verification.md](formal-verification.md)). |
| `--prove-only` | Run formal verification only, skipping all backend codegen and emitting zero bytes (`prove`, `cc`, `lean`, `check`, `dewdrop-dew`). |
| `--prove-strict` | Implies `--prove` and fails closed with `[UNDECIDED]` (exit `4`) if **any** concrete non-`spec` function (or `proof`/`lemma` unit) has no verifiable formal proof statements (`returns`, `invariant`, `decreases`, or `prove`) or contains any `assume`/`sorry`/`axiom` statement (`prove`, `lean`, `cc`, `build`, `run`, `compile`, `check`, `test`, `bench`, `dump ir`, and `dewdrop-dew`). |
| `--prove-c-ub` | Enable `--prove` plus automatic verification of all 5 C99 undefined-behavior classes across C translation units (`cc`, `prove`, `check`, `build`, `dewdrop-dew`). |
| `--cprover-compat` | Define `CBMC=1` and `CPROVER=1` in addition to `__DEWDROP_PROVE__=1` during C99 preprocessing (`cc`, `prove`, `check`, `build`, `run`, `compile`). |
| `--prove-report <json\|PATH>` | Emit a machine-readable JSON formal verification report (`dewdrop.prove-report.v1`) to stderr (`json`) or write it to `PATH`. |
| `--proof-fuel <N>` | Override the per-unit proof evaluator / JIT fuel budget (default `16384`). |
| `--cargo <Cargo.toml\|DIR>` | Resolve a Rust Cargo manifest or `[workspace]` (including `[workspace.dependencies]`, feature unification, `Cargo.lock`, `vendor/`, `$CARGO_HOME/registry/src/`, `FeCtVm`-interpreted `build.rs` and `proc-macro = true` crates, and `pub use` re-exports) and compile all resolved Rust crates directly into the same DewIR compilation unit alongside `.dew`, `.rs`, `.c`, `.zig`, `.k1`, and `.lean` inputs (using `#repr(rust)` for ABI-exact struct layouts; see [docs/rust.md](rust.md)). |
| `--zig-lib-dir <DIR>` | Override the Zig standard library root used to resolve `@import("std")` in `.zig` sources (falls back to `$ZIG_LIB_DIR`; see [docs/zig.md](zig.md)). |
| `--lean-path <DIR>` | Prepend a directory to the Lean 4 `import` search path (searched before bundled `stdlib/lean/`; `-I DIR` is also accepted; see [docs/lean.md](lean.md)). |
| `--time-passes[=summary\|detail\|folded]` | *(Direct `dewdrop-dew`)* Report per-phase or per-sub-pass compile timing to stderr (`summary` keeps parallel compilation; `detail` runs single-threaded with per-sub-pass breakdown and top-16 slowest functions; `folded` emits flamegraph stacks). |
| `--tape-ir` | *(Direct `dewdrop-dew`)* Accept direct SSA-tape input generated by `dewtapefuzz` (`self_host/10_frontend/tape_loader.dew`). |

### 3.4 Native and Wasm Linking

Shared by `build`, `run`, `test`, `bench`, and `link`:

| Flag | Meaning |
| --- | --- |
| `--lockfile PATH` | Path to `dew.lock` for locked foreign packages. |
| `--link-object FILE` | Link a native `.o` or `.a` archive (repeatable). |
| `--link-provider NS FILE` | Bind an `extern "NS"` block to a native object, archive, or shared library (repeatable). |
| `--allow-extern NS` | Allow an `extern "NS"` block to resolve from linked/system libraries (repeatable). |
| `--libc` / `--host-libc` | Link against the host C runtime/libc. |
| `-L DIR` / `--link-dir DIR` | Add native library search directory (repeatable). |
| `-l LIB` / `--link-lib LIB` | Link a system/external library (repeatable). |
| `--link-arg ARG` | Pass a raw argument to the native linker (repeatable). |
| `--text-base ADDR` / `--image-base ADDR` | With `--os none`, set the 4 KiB-aligned bare-metal ELF64 load/text base address (hex `0x...` or decimal U64, e.g. `0x80200000`), placing `.text.boot` strictly at `ADDR` with 4 KiB `PT_LOAD` segments and synthesized `__bss_start`/`__bss_end`/`__stack_top` symbols. |
| `--lma-base ADDR` | With `--os none`, set the 4 KiB-aligned physical load address (`p_paddr`) across RX/RO/RW segments while keeping virtual addresses (`p_vaddr` / `e_entry`) at `--text-base`. |
| `--stack-size BYTES` | With `--os none`, reserve a 16-byte-aligned bare-metal stack above `__bss_end` for `__stack_top` (default `65536` bytes when `__stack_top` is referenced). |
| `--host-tls` | Link the Linux host OpenSSL TLS provider. |
| `--macos-sdk PATH` | macOS SDK path for macOS native linking. |
| `--esm-import NS[=SPEC]` | Declare a static ESM import for `wasm32-js` (repeatable). |
| `--no-top-level-await` | Omit top-level `await` in generated `wasm32-js` ESM wrapper. |
| `--link-module NS FILE` | Link a Wasm provider module for `NS` (`wasm32-js`). |

### 3.5 Filtering and Machine Output (`test` and `bench`)

| Flag | Meaning |
| --- | --- |
| `-k SUBSTR` / `--filter SUBSTR` | Run only test/bench cases whose name contains `SUBSTR`. |
| `--list` | List discovered test/bench cases without executing them. |
| `--json` | Emit machine-readable JSON results. |

---

## 4. Project Discovery, `dew.json`, Auto-Stdlib & Response Files

* **Auto-discovery (`dew.json`):** When invoked with no explicit source files, `dew build`, `dew run`, `dew check`, `dew test`, and `dew bench` walk upward from the current working directory to the nearest `dew.json` (falling back to `.`).
  * `build`, `run`, `check`: load `src/**/*.dew` (or `*.dew` if `src/` does not exist).
  * `test`: load `src/**/*.dew` (or `*.dew`) plus `tests/**/*.dew`; if no `.dew` project is found and a `Cargo.toml` exists (or `--cargo` is supplied), `dew test` automatically discovers the Rust crate entry (`[lib].path`, `src/lib.rs`, or `src/main.rs`) and runs its `#[test]` suite.
  * `bench`: load `src/**/*.dew` (or `*.dew`) plus `benches/**/*.dew` and `tests/**/*.dew`.
* **Automatic stdlib & frontend runtime resolution (`stdlib/manifest.json` & `dew.json` `"stdlib"`):**
  * By default, `dew` scans your source files for referenced stdlib symbols and qualified `Type::method` calls, resolves matching modules and their transitive dependencies from `stdlib/manifest.json` (override path with `DEW_STDLIB_DIR`), and includes them automatically—no manual `stdlib/*.dew` CLI arguments needed.
  * You can also pin explicit modules in `dew.json` via `"stdlib": ["io", "flags", "json"]` or opt out with `--no-auto-stdlib`.
  * *Note on built-in/prelude dot-calls:* Auto-resolution triggers on qualified `Type::method` calls and stdlib-declared type names. Bare dot-calls on built-in/prelude types (such as `xs.reverse()` or `s.starts_with(...)`) require at least one qualified `Type::method` reference or an explicit `"stdlib"` entry in `dew.json`.
  * *Polyglot frontend runtimes:* Unless `--no-auto-stdlib` is passed, `dew` automatically expands and attaches language-specific runtimes and imports when those file extensions are present: `.rs` (`stdlib/rust_rt.dew` + Cargo/out-of-line `mod`), `.zig` (`stdlib/zig_rt.dew` + `@import`/`@embedFile`/`.zon`), `.k1` (`stdlib/k1_rt.dew`), `.lean` (`stdlib/lean_{core,nat,int,bitvec,list}.dew` + `import` graph), and `.c` (demand-resolved pure-Dew `stdlib/libc_*.dew` unless `-ffreestanding` is set under `dew cc`).
* **Response files (`@path/to/sources.txt`):** Any source argument beginning with `@` reads non-empty, non-`#` lines from that file and resolves each entry relative to the response file's directory (falling back to the current working directory if the entry already exists relative to cwd).
