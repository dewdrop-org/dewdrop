# AGENTS.md

Guidance for AI coding agents working in the **Dewdrop** repository.

---

## 1. Communication & Tool-Use Discipline

- **Narrate before calling tools:** Before invoking tools (reading files, searching, editing code, or running commands), briefly tell the user in plain words **what you are about to do and why**. One or two sentences is plenty—keep it crisp so a human following along can verify your intent before side effects happen.
- **Plain words first:** Lead explanations, PR summaries, and issue reports with concrete, plain-English facts.
- **Be exact about evidence and failures:** Distinguish clearly between the compiler/runtime layers when diagnosing a problem—name whether a failure is in the **engine**, **analyzer**, **emitter**, **runtime**, **harness**, or **input**. Record real numbers when measuring; anything unproven is **undecided**, never a verdict.

---

## 2. Pull Requests & Issues: Polite Model Attribution

Whenever you create, draft, or update a pull request or issue in this repository, **politely disclose the AI model name** that assisted with the work:

- **Pull requests:** Follow [`.github/pull_request_template.md`](.github/pull_request_template.md) (`## What changed`, `## Gates run`, `## Measurements`) and always fill in the final line with the actual model name (never leave the placeholder):
  ```markdown
  I used an AI model for this pr: <model name>
  ```
- **Issues:** Follow [`.github/ISSUE_TEMPLATE/bug_report.md`](.github/ISSUE_TEMPLATE/bug_report.md) when filing bugs, and politely add a short attribution line at the bottom of the description:
  ```markdown
  *Drafted with assistance from <model name>.*
  ```

---

## 3. The Dewdrop Philosophy

Dewdrop is a self-hosted, ahead-of-time (AOT) polyglot compiler for **Dew**, **C99**, **Rust**, **Zig**, **Lean 4**, and **K1**. Keep these foundational principles in mind for every design and code change:

1. **Direct-to-SSA, never an AST:**
   Every frontend lowers source directly into strongly-typed 8×32-bit `InstructionTape` (`TapeItem`) SSA rows (`self_host/00_schema/instruction_tape.dew`, `self_host/10_frontend/scalar_tape.dew`) and retains compressed tapes (`ds_compiler_save_tape` / `ds_compiler_load_tape`) across analysis and emission. **Do not introduce an AST** or speculative multi-pass syntax trees.
2. **Small, fast, linear footprint:**
   Source reading uses two sliding windows (`runtime/driver/scanner.dew`) and zero-allocation `(start, end)` token offset pairs (`self_host/10_frontend/lexer.dew`). Compile time and peak RSS should remain linear in program size (the Linux x86-64 release targets ~150 ms median and < 2 MiB peak RSS for compiling the full self-hosted compiler). Measure before and after optimization work.
3. **Self-hosted all the way down (zero Zig, zero libc on Linux):**
   Both the compiler (`self_host/`) and the production checked runtime and compiler driver (`runtime/checked/`, `runtime/driver/`) are written in Dew (`freestanding;` Dew for runtime layers). Linux executables link statically with **no libc** and no dynamic interpreter. Do not reintroduce Zig or unnecessary external runtime dependencies.
4. **Checked, bounded memory safety without a GC:**
   Dew has no garbage collector, no general-purpose heap allocator, no destructors, no unwinding, and no raw pointers in checked code. Safety rests on isolated, bounded regions (activation scratch slots with LIFO reclaim — default 256, profile-configurable `1..4096` via `--profile compact|checked|large` or `--max-scratch-slots N`; 256-node immutable recursive arena; generational checked handles `&T` and `&Array<T>`; opt-in `recursive fn` depth limits — default 256, configurable `1..65536` via `--max-recursion-depth N`; and lexically scoped `spawn`/`join` tasks). Violations deterministically **trap** (native exit code `70`).
5. **Explicitness and disciplined scope:**
   - Zero implicit numeric promotions—binary operands must match types exactly.
   - No `import` statements or module namespaces—package files share one flat scope; cross-package/host boundaries use explicit `extern` declarations and `dew.lock`.
   - Honor the intentional non-goals in [`docs/dew-syntax.md`](docs/dew-syntax.md#12-explicit-non-goals-of-this-compatibility-profile): **no traits/vtables, no closures, no derives, no implicit casts, no exceptions**. Never infer or invent syntax just because Goose or another language has it.
6. **Byte-identical parity & fixed-point discipline:**
   The self-hosted Dew compiler must reproduce itself byte for byte natively and under Wasmtime (`just check-self-host-native-rebuild`). Unintended emission drift is a bug; intentional changes must keep parity fixtures and fixed-point checks passing.

---

## 4. Repository Layout

| Path | Role |
| --- | --- |
| `self_host/` | Self-hosted zero-AST multi-frontend compiler (140 `.dew` files across 5 numbered layers `00_schema/`..`40_driver/`, compiling Dew, C99, Rust, Zig 0.17.1, Lean 4, and K1 onto `InstructionTape` with shared `fe_*` substrate, SSA-tape NLL borrow checker, `--prove` / CIC verifier, and `language_soundness.dew`; ordered manifest in `self_host/sources.txt`, verified by `just check-layers`). |
| `runtime/checked/` | Production checked runtime written in `freestanding;` Dew (memory, packed `Array<U8>`, references, traps, tasks, collections, Linux/macOS/Windows streams/FS/proc/sockets/TLS, SWAR/SIMD & stdlib `ds_*` intrinsics). |
| `runtime/driver/` | Freestanding Dew compiler host (CLI options, feature B-tree, sliding source windows, tape packing, `--time-passes`, `test` launcher). |
| `runtime/bench/` | Freestanding native benchmark harness for `dew bench`. |
| `runtime/linux/`, `runtime/foundation/`, `runtime/wasm/` | Minimal OS/ABI assembly (Linux, macOS, Windows/Winsock2 thunks), per-hart freestanding scratch context (`per_hart_scratch.dew`), WAT adapters, and WASI 0.2 WIT interfaces. |
| `boot/` | Bare-metal boot/trap assembly shims (`boot/rv64_sbi_entry.S` for RV64 OpenSBI S-mode kernels). |
| `stdlib/` | 90 standard library `.dew` modules (`stdlib/README.md` and `docs/guide/05-stdlib-handbook.md`), including 70 auto-resolved modules (core Dew, `proof_*`, `lean_*`, `rust_rt`, `k1_rt`, `checked_math`), 11 pure-Dew C99 `libc_*` modules (+ 27 bundled headers in `stdlib/libc/include/`), 5 native systems/kernel modules, `wasi`/`facet`, `k1_posix`, `zig_rt`, plus 45 Lean 4 modules in `stdlib/lean/`. |
| `tooling/` | Self-hosted Dew developer tooling: `dew` (plus Cargo/Zig/Lean resolvers), `dewlink`, `dewtest` (polyglot Dew/Rust/Zig/K1), `dewbench`, `dewfmt`, `dewdis`, differential fuzzers (`dewfuzz`, `dewtapefuzz`), the Linux package installer `dewpkg` (`tooling/dewpkg/`, host OpenSSL), and the Wasm-backed language service core (`tooling/analysis/`). |
| `dewbug/` | 100% self-hosted Dew-native debugger (DWARF/PDB/Mach-O/PE decoders, `in_tape_reter`, stdio DAP server, OS hosts). See [`docs/debugging-guide.md`](docs/debugging-guide.md) and [`docs/debugging-architecture.md`](docs/debugging-architecture.md). |
| `editors/vscode/` | VS Code extension (TextMate grammar, snippets, Wasm-backed LSP server + Proof Infoview, formatting, native `dewbug` debugging). |
| `scripts/` | Build, CI (`scripts/ci.py`), Wasm link (`link_wasm.py`, `link_wasm_js.py`), install (`install.sh`, `install.ps1`), Python env wrapper (`dew-python`), and verification scripts (non-CI user tooling is 100% compiled Dew). |
| `fixtures/` | Language, polyglot (`rust/`, `zig/`, `k1/`, `lean/`), stdlib, runtime, encoder, debug, kernel, tooling, and regression test fixtures. |
| `docs/` | Human-readable guides (`docs/README.md`, `docs/guide/`), frontend guides (`docs/rust.md`, `docs/zig.md`, `docs/c99.md`, `docs/lean.md`, `docs/k1.md`), debugging docs, and normative specs (`docs/dew-syntax.md`, `docs/cli.md`, `docs/runtime.md`, `docs/self-host.md`, `docs/ir-opcodes.md`, `docs/encoders.md`). |
| `build/dew` | Top-level compiled Dew CLI (`dew` compiles to stdout; `dew build`, `dew run`, `dew check`, `dew prove`, `dew cc`, `dew lean`, `dew lake`, `dew fmt`, `dew test`, `dew bench`, `dew dump ir`, `dew debug`, `dew self-host`, with `--prove` / `--prove-strict` formal verification, `--cargo`, `--zig-lib-dir`, and `--lean-path`). |

### Self-hosted compiler (`build/dewdrop-dew`)
- **`build/dewdrop-dew` (via `build/dew`):** Self-hosted zero-AST multi-frontend compiler for **Dew**, **C99** (`dew cc`), **Rust** (`.rs` / `--cargo`), **Zig 0.17.1** (`.zig` / `--zig-lib-dir`), **Lean 4** (`dew lean` / `dew lake`), and **K1** (`.k1`) (the former Goose Stage-0 bootstrap was retired after `v0.1.0` / tag `bootstrap-goose-final`). Multi-file inputs or **seekable** stdin (pipes fail with exit `2`), writes artifact to stdout; `dew` auto-resolves stdlib modules via `dew.json` and `stdlib/manifest.json` (`--no-auto-stdlib` to opt out). Supports unified `native_bw_core.dew` 4-phase backward native emitters across `x86_64` (AVX2/FMA/BMI v3 by default), `aarch64` (128-bit NEON), and `riscv64` (RV64GC + Zba/Zbb default, `--no-zba`/`--no-zbb` opt-out, `--rvv` for VLEN-agnostic RVV 1.0, plus S-mode/OpenSBI bare-metal kernels via `--os none --profile kernel --per-hart tp`), and `wasm32-wasi`, `wasm32-unknown`, `wasm32-js` (`wasm-js`) (+ `-fp16`) sharing unified mid-end `VEC_PLAN` auto-vectorization (including 128-bit Wasm SIMD + Wasm32 tail calls) and `wasm_opt` local coalescing. Includes `&T` checked reference types, `b'x'` byte character literals, `local` file-private visibility, general `Array<T>` element types (including `Array<F64>`/`Array<F32>`) & struct-owned growable arrays, type-namespaced functions (`fn Type::name<t>(...) -> Ret`) with value/ref method aliasing, `#repr(C|packed|transparent|union|k1|zig|rust)`, profile-configurable bounded caps (`--profile checked|compact|large|kernel`, `--max-specializations N`, `--max-scratch-slots N`, `--max-recursion-depth N`), typed `-F` `#feature` flags, `-D` compile-time global `const` definitions, on-demand runtime linking & executable DCE, up to 32 parameters (warning above 6 on x86-64, 8 on AArch64/RV64), `spawn`/`join`, `guard`, first-class `--prove` / `--prove-strict` / `--prove-c-ub` formal verification, `--test`, `--bench`, `--verify-ir` / `--verify-after-each-pass`, `--tape-ir`, `--time-passes[=summary|detail|folded]`, and `--debug-info=line|full` (`line` only on Wasm; not a bare boolean flag).
- **Seed bootstrap (`just self-host`):** Compiles `self_host/` through a 3-stage fixed point (`seed -> stage1 -> stage2 -> stage3`, verifying `cmp stage2 stage3`) using `DEW_SEED_COMPILER`, an existing local/installed `dewdrop`, or the latest published GitHub release fetched and SHA-256-verified by `scripts/install.sh`.
- **Numbered `self_host/` layers (`just check-layers`):** All 140 compiler files live in monotonic layers `00_schema/` (13 files: IR opcodes, `InstructionTape`, host ABI, `eval_semantics`, `proof_tape`, `cic_tape`, core table/debug/verifier/normalizer primitives) -> `10_frontend/` (67 files: shared `fe_*` substrate + Dew, C99 `c_*.dew`, Rust `rs_*.dew`, Zig `zig_*.dew`, Lean 4 `lean_*.dew`, and K1 `k1_*.dew` zero-AST frontends) -> `20_midend/` (24 files: `ir_legalize`, `borrow_check`, `ssa_analysis`, `return_facts`, `seg_liveness`, `tape_index`, `mem2reg`, `native_ssa_opt`, `recur_opt`, `vec_loop_plan`, `vec_idioms`, `ir_dump`, `proof_*`, `cic_whnf`/`cic_kernel`/`lean_cic_elab`, and `language_soundness`) -> `30_backends/` (33 files: `native_bw_core`, shared native infra, `proof_jit`, `wasm_opt`, + isolated `x86`, `aarch64`, `rv64`, `wasm` families) -> `40_driver/` (3 files: `module.dew`, `main.dew`, `proof_driver.dew`). `build/dewtest check-layers` enforces `layer(caller) >= layer(callee)` and zero cross-backend symbol references.
- **CI & target tiers ([`docs/self-host.md#target-tiers`](docs/self-host.md#target-tiers)):**
  - **Tier 0 (Fast PR Gate — `just ci-tier0` / `just check-tier0`, < 60 s):** Runs immediately after `build` (fixed-point bootstrap + `just tools`) in parallel with `Tier 0 — Formal verification (--prove)` (`checks-formal`, `just check-formal-verify`). `just check-tier0` defaults to fast mode (`--samples 1`, `check-verify-ir --fast`); pass `just check-tier0 "" full` (as `release.yml` and `ci-nightly-matrix` do) for the full 6-config `self_host --verify-ir` sweep + PR #95 fault injection.
  - **Tier 1 (PR Core + Nightly & Release):** PR-blocking `linux-x86_64` + `wasm32` checks (`just ci-core`, `just ci-stdlib-runtime`, `just ci-targets-tooling`) and decoupled `stage-native` + native parity matrix (`linux-x86_64`, `macos-aarch64`, `windows-x86_64` with host-arch single-sample parity on PRs; full 5-platform parity + Wasmtime `self-host-wasm` rebuild on `master` and `release.yml`; pure `docs/**`/`website/**`/`*.md` PRs skip `self-host.yml` via `paths-ignore`), plus `.github/workflows/nightly.yml` (daily schedule, `workflow_dispatch`, and `v*.*.*` tags) running the full 4-ISA QEMU/Wasmtime matrix (`just ci-nightly-matrix`), 10-minute 4-target differential fuzzing (`just ci-nightly-fuzz`), and the 99-benchmark suite + compile-time/RSS tracking (`just ci-nightly-benchmarks`).

---

## 5. Practical Guardrails

### Workflow, Worktrees & Git Hygiene
- **Worktree-first & PR-first:** Do non-trivial work in an isolated git worktree (`t3_worktree_handoff` / `isolation: "worktree"`), never mutating the shared main checkout concurrently with other active threads. Check `git status` and `git branch --show-current` before starting edits.
- **Squash-only PRs:** This repository enforces squash merges—always use `method: "squash"` (never merge commits or rebase merges). Prefer opening a PR so full CI and automated review run rather than pushing large compiler/runtime changes directly to `master`.
- **Checkpoint commits & wave reporting:** During long or multi-wave tasks, commit each verified wave as an atomic checkpoint and report measured numbers after each wave so progress is never lost to quota cutoffs or interrupts.
- **Scratch-file hygiene:** Never drop loose `.dew` files or `dew.json` directly into `/tmp/` (an ancestor `/tmp/dew.json` hijacks LSP discovery) or leave untracked `findings.md` files in the repo root. Always use `mktemp -d` or a subdirectory under `build/`.

### Debugging, Profiling & Timeouts
- **Dogfood `dewbug`:** Use Dewdrop's 100% self-hosted debugger (`just dewbug`, `./build/dewbug`) for debugging Dew programs rather than reaching for `gdb` or `lldb`. See [`docs/debugging-guide.md`](docs/debugging-guide.md) and [`docs/debugging-architecture.md`](docs/debugging-architecture.md).
- **Always bound debugger/emulator commands with `timeout`:** Wrap `dewbug`, `gdb`, QEMU, and interactive probes with a hard timeout (e.g., `timeout 30s ...`) so a hung target or loop can never stall a session.
- **Use `--time-passes` for compiler latency:** Run `build/dewdrop-dew --time-passes ...` to profile compiler phases without `perf` or ad-hoc `gdb` loops.
- **Real benchmarks & RSS measurement:** Never declare an optimization verified from spill counts or synthetic tests alone; run the real benchmark corpus before reporting a win. Use `-Dspills=true` alongside `dewbug` and `--time-passes`. Because `/usr/bin/time` is absent and Python `fork` pollutes `ru_maxrss`, measure peak RSS with `scripts/measure_process.c`.

### Dew & Compiler Invariants
- **Check the spec first:** Read [`docs/dew-syntax.md`](docs/dew-syntax.md) (and [`docs/runtime.md`](docs/runtime.md#compilation-and-effect-contract) for freestanding runtime work) before changing syntax, semantics, or ABI behavior.
- **Named-field, method & decorator syntax:** Separate struct/enum named fields, constructors (`Point::{ x: 1; y: 2 }`), and named patterns (`Point { x; y }`) with **newlines or semicolons (`;`)**, never commas. Decorators always use `#` (`#repr`, `#align`, `#non_zero`, `#section`, `#locality`, `#feature`, `#impl`), never `@`. `#impl(eq|ord|hash|default|and|or|logical_and|logical_or)` attaches only to concrete, non-`extern`, non-`local` type-namespaced methods (`fn Type::name`) matching the implemented type, with `<T: ord>` / `<K: eq + hash>` type-variable constraints. Type-namespaced functions use `fn Type::name<t>(...) -> Ret`; transparent `type` aliases require explicit `Alias::name(...)` qualification while concrete structs/enums/built-ins support dot-calls with automatic `T` ↔ `&T` aliasing.
- **Seed-release compatibility in `self_host/`:** Ensure `self_host/` remains compilable by the latest published Dewdrop release (which CI downloads as the stage-0 seed compiler) before introducing new syntax into the compiler's own source.
- **Freestanding purity & safety:** Any file compiled with `freestanding;` must not introduce implicit runtime calls, checked traps, or managed allocations. Freestanding `ds_*` kernels must validate all caller-mutable `Array<U64>` header fields against actual backing capacities before dereferencing, and remember that freestanding compilation does not automatically inline private helpers on hot paths.
- **Shared Tape IR mid-end first:** New optimizations belong in the shared Tape IR (`self_host/20_midend/native_ssa_opt.dew`) gated by `TargetProfile` (`TPROF_*`) so x86-64, AArch64, RV64, and Wasm32 all benefit; add ISA-specific backend lowering only when a measured benchmark demonstrates a clear need.
- **SSA constants & `OP_DEBUG` preservation:** Use named constants in `self_host/00_schema/ir_opcodes.dew` (`OP_*`, `CODE_FLAG_*`, `MOD_*`) instead of raw opcode literals (`op == 4`, `op == 16`) or ad-hoc bit numbers. Every optimization pass that scans or rewrites SSA tape rows must preserve the parallel debug side-table (`dbg` / `debug_side_remap`) and `OP_DEBUG` (`op == 16`) so `--opt=release --debug-info=full` emits byte-identical `.text` to `--opt=release`.
- **Keep `self_host/sources.txt` & layer boundaries in sync:** If you add or rename files under `self_host/`, place them in the appropriate numbered layer (`00_schema/`..`40_driver/`), update `self_host/sources.txt` in monotonic layer order, and run `just check-layers`.
- **Fix root causes, never work around compiler bugs:** If adopting a Dew feature (e.g., `local fn`) exposes a compiler bug, fix the compiler and add a regression test—do not silently revert usages.
- **No silent fallbacks or blind bytecode edits:** Verification scripts must fail loudly on tool or architecture errors (use `llvm-objcopy`/`llvm-objdump` for cross-ISA ELF inspection; never fall back to whole `.o` size). Verify any edit to raw machine-code constants via `llvm-objdump` disassembly, and update `native_clobber.dew` and `check_register_clobbers.dew` alongside any register or clobber fix.
- **Optimization materiality:** Do not discard substantial target runtime or code-size wins over trivial secondary noise (<0.5% compile RSS/time drift or a few bytes of `.text`). Keep reverted experiments on a branch or patch file rather than discarding them with `git checkout`.
- **Multi-agent campaigns:** Partition parallel workers by explicit disjoint path globs (separating `stdlib/`, `runtime/checked/`, and `self_host/`) to avoid cross-slice rebase collisions.
- **Never commit generated artifacts:** Keep build outputs inside `build/` and leave the working tree clean of stray scratch files.

### Pre-PR Checks & Release Checklist
- **Pre-PR scope checks:**
  - After rebasing onto a moved `origin/master`, run `git diff --name-status ORIG_HEAD..HEAD` to catch newly added files that belong in your migration.
  - Touching `stdlib/` → run `just check-stdlib-manifest && just check-stdlib-modules` (`fixtures/stdlib/<stem>.dew` must match `stdlib/<stem>.dew`).
  - Touching `self_host/20_midend/` or `self_host/30_backends/` → run `just check-cross` locally.
  - Touching `tooling/cli/` paths → verify Windows `\` separators and `C:\` drive-letter handling.
  - Prefer POSIX `sh` or compiled Dew over introducing new Python scripts when existing commands suffice.
- **Release checklist (before tagging `vX.Y.Z`):**
  1. Dry-run `build_release_tools.py` locally.
  2. Verify `packages/cli/package.json` `repository.url` matches `dewdrop-org/dewdrop`.
  3. Rebuild `just language-service` before building `website/dist`.
  4. Watch the Release workflow until all assets publish.
  5. In `website/`, run `npm ci && npm run build && npm test`, then upload `website/dist/` over `ps-7-0:/var/www/html/main` without deleting existing files (check `/etc/nginx/` for host config; never run `grep -r ~/`).

---

## 6. Verification Gates

Pinned tools are listed in [`.mise.toml`](.mise.toml) (`mise trust && mise install`). `justfile` automatically resolves a `wasmtime`-capable Python via `scripts/dew-python` (falling back to `build/.venv`, `build/check-env`, or `uv run --with-requirements requirements-check.txt`).

> **Note on `just` recipes:** Several recipes accept variadic `*args` (`fetch-seed`, `test`, `check-foundation`, `check-checked-runtime`, `check-stdlib-modules`, `check-native-ffi`, `check-ir-dump`, `check-fuzz`, `fuzz-smoke`, `check-tape-fuzz`, `tape-fuzz-smoke`). Always run them in **separate** `just` commands (`just check-checked-runtime && just check`), never chained in one `just` call.

```sh
just check-tier0                               # Fast Tier 0 PR gate (< 60s): compile budget, verify-ir, clobber, layers, schema, checked & proof fixtures
just check-compile-budget                      # Self-compile latency, peak RSS, dd_copy == 0, and w=0/default parity guard
just pre-pr                                    # CI-critical local meta-gate (run before opening a PR)
just self-host                                 # Build fixed-point build/dewdrop-dew from seed Dewdrop compiler
just fetch-seed                                # Download and verify the latest published Dewdrop seed binary
just tools                                     # Build standalone tools (dew, dewlink, dewfmt, dewbug, dewtest, dewbench, dewdis, dewpkg)
just check-dewpkg                              # Package contracts, resolution, install, and consumer build
just install                                   # Install self-hosted compiler + tools into ~/.dewdrop and ~/.local/bin
just test <path/to/test.dew ...>               # Run first-class Dew tests (bare `./dew test` at repo root has no sources)
./dew bench <path/to/bench.dew>                # Run first-class Dew benchmarks (bench "..." { ... })
just check-fmt                                 # Build language-service + dewfmt and run formatter suite
just check                                     # Stdlib, feature flags, opaque/newtypes, methods, local, &T, and profile caps
just check-foundation                          # Freestanding runtime foundation with self-hosted compiler
just check-self-host-native                    # Self-hosted native parity and compile-time/RSS benchmark
just check-self-host-native-rebuild            # Full self-rebuild & byte-identical fixed-point gate (native + Wasmtime)
just check-checked-runtime                     # Production freestanding Dew checked runtime checks
just check-stdlib-modules [fixture-groups...]  # Stdlib suite (takes fixture stems from fixtures/stdlib/, e.g. `hash` `collections`)
just check-io-net-tls-wasi2                    # Streams, sync FS, IPv4/IPv6 TCP+UDP, WASI 0.2, and host TLS
just check-scoped-tasks                        # Native worker pool + WASI serial task semantics
just check-foreign-imports                     # extern blocks and dew.lock package resolution
just check-native-ffi                          # C / Rust / foreign Zig native FFI linking checks
just check-wasm-runtime                        # WASI Preview 1 and Facet 0.1 runtime checks
just check-wasm-js                             # wasm32-js ESM + TypeScript bundle checks
just check-wide-params                         # Up to 32 function parameters & target spill warnings
just check-clobber                             # Register-clobber verifier checks
just check-spills                              # Register-spill, nested-loop spill, remat, and x86 backward coverage checks
just check-diagnostics                         # Line/column source diagnostic checks
just check-opaque-newtypes                     # Opaque ADT & thin newtype enum checks
just check-type-namespaced-functions           # Type-namespaced methods & value/ref receiver aliasing checks
just check-unary-ref-types                     # Unary `&T` reference type & `Ref<T>` removal checks
just check-byte-char-literals                  # Byte character literal (`b'x'`) checks
just check-local-visibility                    # File-private (`local`) visibility checks
just check-impl-decorators                     # #impl(eq|ord|hash|default|and|or|logical_and|logical_or), constraints & generic Array::sort
just check-profile-caps                        # Profile-configurable bounded capacity caps checks
just check-recursive-opts                      # Recursive function optimization checks (TCO, shrink-wrap, self-inline, probe)
just check-native-memory                       # Native memory, layouts, atomics, kernel profile & allocator checks
just check-ir-dump                             # Self-hosted SSA tape IR disassembler & --guards checks
just check-verify-ir                           # Opt-in SSA IR verifier (--verify-ir) & capacity guard checks
just check-vec-loop-plan                       # Mid-end VEC_PLAN IR, TargetProfile gating & 4-ISA parity checks
just check-layers                              # Numbered self_host/ layer directionality & cross-backend check (dewtest)
just check-backend-isolation                   # Cross-backend isolation boundary checks in self_host/
just check-ir-schema                           # IR schema single-source-of-truth & raw-opcode ratchet checks
just check-scalar-bitmanip-wide-ops            # First-class scalar bit-manip, math, and wide-arithmetic checks
just check-fuzz                                # Deterministic 15-seed 4-target differential fuzz smoke (dewfuzz)
just check-tape-fuzz                           # Deterministic 20-seed 4-target direct SSA-tape fuzz smoke (dewtapefuzz)
just check-bench                               # First-class bench / black_box / dewbench suite
just check-cli                                 # Standalone CLI/linker/test/bench/dewdis consistency checks
just check-language-service                    # TextMate grammar, Wasm-backed LSP, and formatter suite
just check-dewbug                              # 100% self-hosted dewbug debugger checks
just check-cross                               # x86-64, AArch64, and RV64 (non-RVV + explicit RVV) QEMU cross-target checks
just check-encoders                            # Self-hosted x86-64, RV64 privileged, and RV64 Zba/Zbb encoder checks
just check-c                                   # Native C99 frontend (`dew cc`), streaming preprocessor & pure-Dew libc suite
just check-rust                                # Native Rust frontend, SSA-tape NLL borrow checker, Cargo/FeCtVm & 6-lang interop
just check-zig                                 # Native Zig 0.17.1 frontend (4 targets, negative diagnostics, traps & Dew interop)
just check-k1                                  # Native K1 frontend conformance, runtime helpers & regressions
just check-lean                                # Full native Lean 4 suite (45 stdlib/lean modules, 60-proof corpus, dew lake, interop)
just check-lean-smoke                          # Fast Tier 0 Lean 4 smoke gate + 60-proof corpus
just check-dewir-parity                        # 5-way DewIR parity (FeCtVm comptime + 4 ISAs)
just check-formal-verify                       # First-class `--prove` formal verification, proof-tape, fact-bridge & 426/426 full-repo suite
just check-self-host-prove                     # Formally verify all 140 self_host/ compiler modules with `--prove-strict` (x86_64 + wasm32)
just release-linux                             # Stripped Linux release + byte-identical output check
```
