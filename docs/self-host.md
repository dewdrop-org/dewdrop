# Dew self-hosted compiler

The implementation under `self_host/` (140 files across 5 numbered layers listed
in `self_host/sources.txt`) compiles **Dew**, **C99** (`dew cc`), **Rust** (`.rs`),
**Zig 0.17.1** (`.zig`), **Lean 4** (`.lean`), and **K1** (`.k1`) directly into
Dewdrop's strongly-typed 8×32-bit SSA `InstructionTape` (DewIR), targeting
WebAssembly (`wasm32-wasi`, `wasm32-unknown`, `wasm32-js`) and relocatable
x86-64, AArch64, and RV64 ELF64 objects. The former Goose Stage-0
bootstrap was retired after `v0.1.0` (preserved at tag `bootstrap-goose-final`).
Today `just self-host` builds `build/dewdrop-dew` directly from a seed Dewdrop
binary (`DEW_SEED_COMPILER`, an existing local/installed `dewdrop`, or the latest
verified GitHub release fetched by `scripts/install.sh`). On native Linux x86-64,
`just self-host` runs a 3-stage fixed point (`seed -> stage1 -> stage2 -> stage3`),
verifying `cmp stage2 stage3` byte for byte before installing `build/dewdrop-dew`.
The rebuilt native and WASI compilers reproduce all fixture modules and native
objects byte for byte under `just check-self-host-native-rebuild`.

```sh
mise install
just self-host
printf 'pub fn main()->U32 { 42 }\n' > build/example.dew
build/dewdrop-dew --target=wasm32-unknown < build/example.dew > build/example.wasm
build/dewdrop-dew < build/example.dew > build/example.o
build/dewlink build/example.o -o build/example --os linux --target x86_64
just check-self-host-native
just check-self-host-native-rebuild
just release-linux
```

`just release-linux` leaves the debuggable compiler at `build/dewdrop-dew` and
writes the compact release to `build/dewdrop-dew-stripped`. It applies GNU
`strip -s --strip-section-headers` and removes `.eh_frame`, `.eh_frame_hdr`, and
`.comment`, then requires the stripped and unstripped compilers to reproduce the
same self-hosted Wasm byte for byte. Set `STRIP` to select a compatible GNU
strip executable. The compact artifact intentionally has no symbols, unwind
metadata, or ELF section table; retain the unstripped binary for debugging and
core-dump symbolization.

The native command defaults to the architecture it was built for: x86-64,
AArch64, or RV64. It accepts one or more source paths and reads a seekable
source file on stdin when given no paths. The WASI command defaults to
`wasm32-wasi` and takes source paths relative to the first preopened directory.
Use `--target=TARGET` to select `x86_64`, `aarch64`, `riscv64`,
`wasm32-unknown`, `wasm32-wasi`, or `wasm32-js` (`wasm-js`). Add `-fp16` to the
target value for the FP16 profile.
Guards such as `#feature(target == "wasm32-wasi")` use the selected target.
Use `--os=OS` to override the [output environment](dew-syntax.md#22-feature-flags)
seen by feature guards.
Core Wasm targets emit a core module; link it with `scripts/link_wasm.py`
(or `--wasi2` for an adapter-free WASI 0.2 component) to produce a WASI command,
or use `dew build --target=wasm-js -o OUTPUT ...` to emit a `.wasm` + `.mjs` +
`.d.ts` ESM bundle.
Both commands write diagnostics to stderr and emit an artifact to stdout after
accepting the entire package.

Native compiler archives ship 100% compiled Dew binaries (`dewdrop`, `dew`,
`dewlink`, `dewfmt`, `dewtest`, `dewbench`, `dewdis`, plus `dewbug` on
`x86_64`/`aarch64` and `dewpkg` on Linux; `.exe` on Windows) along with
`runtime/`, `stdlib/` (90 modules + 27 C99 `stdlib/libc/include/` headers + 45 `stdlib/lean/` modules), and
`LICENSE`—with zero Python or Node.js wrapper scripts required. Add the extracted
directory to PATH (or use `scripts/install.sh` / `scripts/install.ps1`). On Linux
and macOS, the compiler binary also accepts `test` directly, for example
`build/dewdrop-dew test source.dew` in a checkout.

The compiler caches two source windows across all files. The first file and
files larger than 64 KiB use 32 KiB windows. The other files use 4 KiB windows.
It stages 3 KiB of output at a time on native targets and 64 KiB at a time on
WebAssembly targets (`runtime/driver/artifact.dew`).
The lexer passes tokens as pairs of source offsets without allocating records.
Linux x86-64, AArch64, and RV64 use the libc-free runtime. Build other host
executables with `build/dew self-host <platform> <output> --compiler build/dewdrop-dew`
and the appropriate platform from `linux-x86_64`, `linux-aarch64`,
`linux-riscv64`, `macos-aarch64`, `macos-x86_64`, and `windows-x86_64`.

To measure the native Linux self-build with the same Wasm target as the parity
check, run this after `just check-self-host-native-rebuild`:

```sh
cc -O2 scripts/measure_process.c -o build/measure-process
build/measure-process build/self-rebuild/dewdrop-native --target=wasm32-wasi \
  $(sed 's|^|self_host/|' self_host/sources.txt) > build/self-build-budget.wasm
```

The monitor reports elapsed nanoseconds and peak RSS in bytes for the compiler
process. The [migration performance record](runtime.md#performance-measurements) describes comparable build and execution measurements. The former Linux x86-64 budgets are recorded in the [archived optimization history](archive/tape-ideas.md#historical-self-build-budget-milestones).

The [retained-tape scaling benchmark](retained-tape-scaling.md) generates up to
16,384 input-dependent public routines and records raw wall-time and peak-RSS
samples for both Wasm and x86-64 emission.

## Target tiers

Dewdrop organizes compiler, runtime, and CI verification into explicit tiers backed by single-source-of-truth `justfile` and `scripts/ci.py` runner commands:

| Tier | Scope | Required gates |
| --- | --- | --- |
| **Tier 0 (Fast PR Gate, `just ci-tier0` / `just check-tier0`)** | Fast first-signal gate right after `build` (fixed-point bootstrap + `just tools`) in `.github/workflows/self-host.yml` (paired with parallel `checks-formal`) and Stage 1 of `.github/workflows/release.yml` (< 60 s in fast mode) | Self-compile budget & determinism (`just check-compile-budget`: `dd_copy == 0`, `w=0 == default` parity, peak RSS & latency), SSA IR verifier (`--verify-ir` / `--verify-after-each-pass` via `just check-verify-ir`, `--fast` on PRs and full 6-config sweep via `just check-tier0 "" full` on release/nightly), `--opt=release --debug-info=full` `.text` byte-identity (`just check-x86-backward-coverage`), register-clobber verification (`--verify-clobber` via `just check-clobber`), numbered-layer directionality (`just check-layers`), cross-backend isolation (`just check-backend-isolation`), IR schema integrity (`just check-ir-schema`), fast self-host parity (`just check-self-host-native`), parallel formal verification (`just check-formal-verify`), and fast proof-fixture verification (`just check-proofs-fast` over `fixtures/proofs/`). |
| **Tier 1 (PR Core + Nightly & Release)** | **PR-blocking:** `linux-x86_64`, `wasm32` (`wasm32-wasi`, `wasm32-unknown`, `wasm32-js`), plus decoupled `stage-native` and 3-platform native parity matrix (`linux-x86_64`, `macos-aarch64`, `windows-x86_64`) on compiler/runtime changes (all 5 platforms including `linux-aarch64` and `macos-x86_64` on `master`; pure `docs/**`/`website/**`/`*.md` PRs skip via `paths-ignore`). **Nightly & Release (`.github/workflows/nightly.yml`, `.github/workflows/release.yml`):** full 4-ISA QEMU/Wasmtime matrix, Windows/macOS/Linux/RV64 release builds. | PR: 3-stage fixed-point bootstrap (`cmp stage2 stage3` via `just ci-bootstrap-self-host`), `just ci-core`, `just ci-stdlib-runtime`, `just ci-targets-tooling`, and `python scripts/ci.py verify-native --mode pr` (host-arch single-sample parity + all fixtures/probes). Master/Nightly/Release: full Wasmtime + native `check-self-host-rebuild` & `check-self-host-native-rebuild`, full 4-ISA QEMU/Wasmtime matrix (`just ci-nightly-matrix`), extended 10-minute 4-target differential fuzzing (`just ci-nightly-fuzz` running `dewfuzz` + `dewtapefuzz` with `--verify-after-each-pass` and `--verify-clobber`), and the full 99-benchmark suite + compile-time/peak-RSS regression tracking (`just ci-nightly-benchmarks`). |

Every PR must keep Tier 0 and PR-blocking Tier 1 jobs green before merge. `.github/workflows/nightly.yml` runs the extended Tier 1 matrix daily (`schedule`), on manual `workflow_dispatch`, and on every `v*.*.*` release tag.

## Numbered `self_host/` layers and `dewtest check-layers`

All files in `self_host/sources.txt` are partitioned into five explicit
numbered layers ordered monotonically from `00` to `40`:

| Layer | Directory | Role |
| --- | --- | --- |
| `00` | `self_host/00_schema/` *(13 files)* | Canonical IR opcodes, type IDs, module/tape/fixup/guard constants (`ir_opcodes.dew`), strongly-typed 8×32-bit `TapeItem` / `InstructionTape` (`instruction_tape.dew`), host ABI `extern` hooks (`host_abi.dew`), low-level table/buffer/runtime descriptors (`module_table.dew`, `native_bytes.dew`, `tape_core.dew`, `wasm_runtime.dew`), parallel debug (`debug_tape.dew`), proof (`proof_tape.dew`), and proof-only CIC (`cic_tape.dew`) arenas, shared scalar semantics (`eval_semantics.dew`, shared with `dewbug`), normalizer (`tape_normalize.dew`), and SSA IR verifier (`verify_ir.dew`). |
| `10` | `self_host/10_frontend/` *(67 files)* | Shared zero-AST `fe_*` substrate (`fe_scan_simd.dew`, `fe_types.dew`, `fe_decl_graph.dew`, `fe_builder.dew`, `fe_pattern.dew`, `fe_comptime.dew` universal DewIR SSA VM) and all six zero-AST frontends: **Dew** (lexer, parser, feature guards, diagnostics, type syntax, generics, records/tuples/enums/arrays, patterns, `guard`, loop rewrites, `proof_lower.dew`, direct-to-SSA tape construction, last-use copy elision, `--tape-ir` loader), **C99** (`c_*.dew`), **Rust** (`rs_*.dew`, `macro_rules!`, `FeCtVm` proc-macros & `build.rs`), **Zig 0.17.1** (`zig_*.dew`), **Lean 4** (`lean_*.dew`), and **K1** (`k1_*.dew`), plus declaration/body evaluation (`module_eval.dew`). |
| `20` | `self_host/20_midend/` *(24 files)* | Shared post-frontend `InstructionTape` analysis, legalization, borrow checking, and optimization passes (`ir_legalize.dew`, `borrow_check.dew` CFG-aware SSA-tape NLL borrow checker, `ssa_analysis.dew`, `return_facts.dew`, `seg_liveness.dew`, `tape_index.dew`, `mem2reg.dew`, `native_ssa_opt.dew`, `recur_opt.dew`, `vec_loop_plan.dew`, `vec_idioms.dew`, `ir_dump.dew`), the `--prove` formal verification & Lean 4 CIC pipeline (`proof_check.dew`, `proof_abstract.dew`, `proof_induct.dew`, `proof_eval.dew`, `proof_goal_stack.dew`, `proof_tactics.dew`, `proof_sat.dew`, `proof_opt_bridge.dew`, `cic_whnf.dew`, `cic_kernel.dew`, `lean_cic_elab.dew`), and overarching T1/T2/T3 language soundness theorem suite (`language_soundness.dew`). |
| `30` | `self_host/30_backends/` *(33 files)* | Shared native lowering/debug/ELF/JIT infrastructure (`native_bw_core.dew` with 32 target-neutral backward-emitter helpers, `native_machine.dew`, `native_simd.dew`, `native_clobber.dew`, `native_map.dew`, `native_raw.dew`, `native_ptr_emit.dew`, `byte_reduction.dew`, `plan_scalar.dew`, `native_tape.dew`, `native_debug.dew`, `native_debug_types.dew`, `elf.dew` with identical-tape folding, `proof_jit.dew`) and strictly isolated target families: `x86` (`x86*.dew`), `aarch64` (`aarch64*.dew`, `native_aarch64.dew`), `rv64` (`riscv64.dew`, `rv64*.dew`, `native_rv64.dew`), and `wasm` (`scalar_wasm.dew`, `wasm_*.dew`, `wasm_opt.dew`, `js_abi.dew`). |
| `40` | `self_host/40_driver/` *(3 files)* | Top-level compilation pipeline orchestration (`module.dew`), `--prove` verification driver (`proof_driver.dew`), and executable entry point (`main.dew`). |

The self-hosted verifier `build/dewtest check-layers` (alias `layers`, invoked
via `just check-layers` and `just pre-pr`) reads `self_host/sources.txt` and
statically enforces three invariants:

1. **Monotonic numbered layout:** every manifest entry resides in `00_schema/`,
   `10_frontend/`, `20_midend/`, `30_backends/`, or `40_driver/` in
   non-decreasing layer order.
2. **Strict downward directionality (`layer(caller) >= layer(callee)`):** no
   file in layer `N` calls or references symbols defined in layer `> N`
   (comments, nested block comments, and string/char literals are stripped).
3. **Cross-backend isolation:** within `30_backends/`, no target family
   (`x86`, `aarch64`, `rv64`, `wasm`) references symbols owned by another
   target family.

Pass `--self-test` (`just check-layers` does this automatically) to also run
positive and negative temp-directory fixture tests verifying that upward-layer
calls, cross-backend calls, non-monotonic manifests, and invalid prefixes are
rejected with a non-zero exit code.

## Shared mid-end, 4-phase backward emitters, and IR verification

Target-independent SSA optimizations live in the shared Tape IR mid-end
(`self_host/20_midend/native_ssa_opt.dew`), post-frontend normalizer
(`self_host/00_schema/tape_normalize.dew`), recursive optimizer (`self_host/20_midend/recur_opt.dew`),
last-use copy elider (`self_host/10_frontend/copy_elision.dew`), and scalar planner
(`plan_scalar_with_debug` in `self_host/30_backends/plan_scalar.dew`), gated by a single
packed `TargetProfile` (`TPROF_*` capability/profitability flags and vector
width). Shared passes — including dominating load/length CSE and store-to-load
forwarding (`native_cse_dominating_loads`), nested/outer-loop LICM and affine
IVSR (`native_loop_licm_ivsr`), pure diamond if-conversion
(`native_ifconv_diamonds`), demanded SIMD lane elimination
(`native_elim_dead_simd_lanes`), integer reinterpret aliasing
(`native_alias_int_reinterprets`), local CSE, range-proven mask elision,
interprocedural return-fact ranges & array min-length propagation
(`self_host/20_midend/return_facts.dew`), tail-call optimization / shrink-wrapping /
1-level self-inlining (`self_host/20_midend/recur_opt.dew`), and CFG liveness-based
`OP_OBJECT_COPY` elision (`self_host/10_frontend/copy_elision.dew`) — run across x86-64,
AArch64, RV64, and Wasm32 wherever `TargetProfile` enables them.

- **Unified 4-ISA `VEC_PLAN` auto-vectorization:** `self_host/20_midend/vec_loop_plan.dew`
  and `self_host/20_midend/vec_idioms.dew` produce validated target-neutral `VEC_PLAN`
  tables (see [`docs/internals/vec-plan-ir.md`](internals/vec-plan-ir.md))
  consumed by thin, strictly backend-isolated emitters for all four ISAs:
  `self_host/30_backends/x86_vec_emit.dew` (AVX2/FMA + SSE2), `self_host/30_backends/aarch64_vec_emit.dew`
  (128-bit NEON), `self_host/30_backends/rv64_vec_emit.dew` (VLEN-agnostic RVV 1.0 under
  `--rvv`), and `self_host/30_backends/wasm_vec_emit.dew` (128-bit Wasm `v128` SIMD).
- **4-phase backward native emitters & unified `native_bw_core.dew`:** All legacy
  forward native emitters have been deleted. Code generation for x86-64
  (`self_host/30_backends/x86_backward.dew` at 100% coverage, supported by `x86_abi.dew`
  and `x86_peepholes.dew`), AArch64 (`self_host/30_backends/aarch64_backward.dew`), and
  RV64 (`self_host/30_backends/rv64_backward.dew` with Belady's MIN and 1-step forwarding)
  shares 32 target-neutral backward helpers in `self_host/30_backends/native_bw_core.dew`
  and loop-depth (`10^depth`) spill weighting in `self_host/20_midend/seg_liveness.dew`,
  plus fast identical-tape folding (`elf_fold_identical_tapes`) in `elf.dew`.
- **`InstructionTape`, unified DewIR legalization, polyglot frontends & v0.8.0 performance:**
  - All 5 compiler layers operate natively on strongly-typed 8×32-bit `InstructionTape` (`Array<TapeItem>`, `self_host/00_schema/instruction_tape.dew`) with dense 0-based `NodeId` indexing; `self_host/20_midend/ir_legalize.dew` canonicalizes target-independent trunc-sat, explicit FMA, bool/sub-word memory, narrow div overflow, and Wasm32 atomics once for all six frontends.
  - `self_host/20_midend/mem2reg.dew` promotes eligible `OP_STACK_ALLOCA` locals into SSA registers/phis; `self_host/20_midend/borrow_check.dew` runs CFG-sensitive SSA-tape NLL borrow checking for Rust with complete post-verify erasure; `OP_MEM_LOAD`/`OP_MEM_STORE` use direct operands, `OP_SELECT` is a single value-producing SSA row, and `native_thread_empty_blocks` threads jumps through forwarding blocks.
  - `self_host/30_backends/wasm_opt.dew` and `wasm_vec_emit.dew` enable Wasm32 tail calls (`WASM_ENABLE_TAIL_CALL`), `v3_inline` for Wasm32, `VEC_IDIOM`/prefix-scan/2×-GEMM SIMD emitters, 32-bit slot pointers, hoisted loop probes, memory-0 fast paths, linear-scan fixed-home local coalescing, and curated `wasm-opt` release passes (**1.53× faster Wasm32** in v0.8.0, alongside **-28% compile peak RSS** and **2.3× faster `--prove-strict` proofs**).
  - Shared `fe_*.dew` modules (`fe_scan_simd`, `fe_types`, `fe_decl_graph`, `fe_builder`, `fe_pattern`, `fe_comptime`) power the zero-AST C99 (`docs/c99.md`), Rust (`docs/rust.md`), Zig 0.17.1 (`docs/zig.md`), Lean 4 (`docs/lean.md`), and K1 (`docs/k1.md`) frontends alongside Dew.
  - `self_host/20_midend/proof_*.dew`, `cic_*.dew`, `lean_cic_elab.dew`, `self_host/30_backends/proof_jit.dew`, and `self_host/40_driver/proof_driver.dew` implement opt-in `--prove` / `--prove-strict` formal verification with verified fact promotion into the optimizer (see [`docs/formal-verification.md`](formal-verification.md)).
- **Opt-in SSA IR verifier & differential fuzzing:** Pass `--verify-ir` or
  `--verify-after-each-pass` to run `self_host/00_schema/verify_ir.dew` across pipeline
  and pass boundaries (checking dominance, SSA types, normalized-stage
  invariants, zero surviving `OP_DEBUG` rows post-normalization, liveness, and
  homing). Run `just check-fuzz` (`build/dewfuzz`) and `just check-tape-fuzz`
  (`build/dewtapefuzz` targeting `--tape-ir` via `self_host/10_frontend/tape_loader.dew`)
  for deterministic 4-target differential fuzzing across x86-64, AArch64, RV64,
  and `wasm32-wasi`.

**Backend discipline:** New optimizations belong in the shared Tape IR
(`self_host/20_midend/native_ssa_opt.dew`) gated by `TargetProfile` (`TPROF_*`) first;
add ISA-specific lowering in a target emitter only when a measured benchmark
demonstrates a clear need. Cross-backend boundaries are enforced by
`just check-backend-isolation` and IR schema constants by `just check-ir-schema`.
Any mid-end pass that inserts, deletes, or reorders tape rows must update the
parallel debug side-table (`dbg` via `debug_side_remap` in
`self_host/00_schema/debug_tape.dew`) so `--opt=release --debug-info=full` keeps
byte-identical `.text` to `--opt=release` on every native target.

## Native register diagnostics

Both options are off by default. They run while the self-hosted compiler emits
native code and send diagnostics to stderr. Successful compilations emit the
same object bytes with either option enabled.

- `--verify-clobber` checks native register assignments (`x86_64`, `aarch64`, and
  `riscv64`, implemented in `self_host/30_backends/native_clobber.dew`) for overlapping live
  values in general-purpose and vector/FP registers and for values left in
  caller-saved registers across calls. A violation names the register and
  gives the function location. The compiler exits with status `1` before
  writing the object.
- `--warn-spills` warns on x86-64, AArch64, and RV64 when a function emits at
  least 16 stack-home loads and stores combined. The warning gives both
  static access counts. An x86 read-modify-write counts as one load and
  one store. The counts exclude the prologue, register saves and restores,
  and temporary stack traffic for passing arguments or shuffling values.
  A count of `4095+` is a lower bound. The compiler still writes the object.

After `just self-host`, run both checks from the repository root.

```sh
build/dew --target=x86_64 --verify-clobber --warn-spills \
  fixtures/simd-loops.dew > build/simd-loops.o
```

The spill warning for `main` appears on stderr, and the object goes to
`build/simd-loops.o`. Run `just check-clobber` and `just check-spills` to
verify the diagnostics and compare object bytes.

Optimized native builds (`x86-64`, `aarch64`, and `riscv64`, excluding
WebAssembly) schedule instructions before assigning register and stack homes.
This includes release builds with line or full debug information.
Use `--no-lifetime-window` to disable scheduling for a comparison.
Debug optimization mode preserves source order.

The scheduler groups up to 14 integer operations and checked record-field
accesses across at most 96 non-debug tape rows. It records SSA dependencies and the
order required by memory effects and traps. A successful write establishes
that the same handle contains every word through the written offset. Reads
within that extent may cross writes to other words of the same handle.
Unknown handles can alias. Calls, branches, guards, floating-point operations,
and unmodeled instructions end the search window.

For windows with at least four operations and modeled peak pressure of at
least six scalar values, two subset searches minimize the peak live count
and then the sum of live counts after each operation. Constants can be
rematerialized. Live inputs and values consumed outside the window contribute
to the score. Equal scores preserve the original order. The score models
register pressure. Execution time also depends on load latency, dependencies,
and the instructions selected by the emitter.

The subsequent four-entry ring-buffer pass can delay single-use integer
arithmetic across an ordinary call when its inputs already survive to the use,
and short-lived single-use integer temporaries can use scratch registers instead
of stack homes on all three native targets. On x86-64, the checked field emitter
also reuses proven word bounds on an active slot probe. Run
`just check-spills` and
`build/dew test fixtures/x86-effect-scheduling.dew`
to exercise the scheduling and probe-refresh paths.

### Workload-guided loop alignment

On Linux x86-64, `build/dew build --tune-loop-alignment -o build/app app.dew`
builds the ordinary executable and an alignment candidate. Supply representative
program arguments with repeated `--training-arg=ARG`. Use a repeatable workload
that can safely run multiple times in the build's working directory, reads from
an empty stdin, exits successfully, and produces deterministic stdout.

If both objects are identical, the build links once and skips training.
Otherwise, when the executables differ, it warms each once, runs ten alternating
pairs, checks stdout, and compares elapsed wall time. It selects the aligned
executable for a median paired saving of at least 2% with at least eight wins.
The decision applies to the whole executable on the training machine and input.

Use `--align-loops=auto` to generate the candidate directly. The x86 emitter
considers compact innermost unsigned counted loops, including eligible checked
accesses. It skips known counts below 64 emitted iterations. Input-dependent
bounds and nested loop-invariant steps are estimates. It adds a single NOP
only when at most seven bytes will align the backedge target to 16 bytes.
Ordinary builds keep their current layout. Run `just check-loop-alignment` to
verify the selection rule.

## Package sources

Pass the package's source paths together. Top-level declarations in any of
these files can refer to each other directly. Native paths resolve from the
working directory. For the WASI compiler, preopen the directory containing
the sources.

```sh
build/dewdrop-dew main.dew math.dew > project.o
build/dewdrop-dew --target=wasm32-unknown main.dew math.dew > project.wasm
```

Use [`extern`](dew-syntax.md#2-module-grammar-and-declarations) for calls to an installed
package or a host binding. The compiler reserves the `import` keyword.

The Dew compiler's ordered 140-file manifest lives in `self_host/sources.txt`,
partitioned across `00_schema/`..`40_driver/` and enforced by `just check-layers`.
`just self-host` and `just check-self-host-native-rebuild` compile those files
directly and compare consecutive native and Wasm stages byte for byte.

## Compiler coverage

The module pass indexes declarations by source range, resolves forward private
calls, and assigns function indices from reachability. The scalar backend
allocates SSA homes and retains calls even when their return values fold. It
keeps packed analyzed tapes for emission. It derives exact result facts from
reachable returns, including fall-through, and solves recursive return
equations before materializing facts at call sites. Calls retain their effects.
The native backend uses callee-saved registers for its first four homes,
reuses spill slots, and resolves calls within the generated text. The current coverage includes `Bool`, `U8`, `U32`, `I32`, `U64`, `I64`, `F32`,
and `F64` parameters and results (up to 32 parameters with standard ABI stack
spillover and target-aware spill warnings past 6 on x86-64 or 8 on AArch64 and
RV64), public and private calls, ordinary foreign calls, `--test` test entries,
`--bench` benchmark entries with `black_box`, `--debug-info` source debugging
metadata (`DEWDBG02`/`DEWTYP01`/`DEWSRC01`), and `wasm32-js` (`DEWJS01`) ESM
metadata.
The backends emit scalar comparisons, integer and floating-point arithmetic,
and integer shifts. The native backends pass mixed integer and floating-point
arguments in the platform ABI's separate register classes. The compiler rounds
decimal literals directly to their requested width with ties to even. Wasm
constant folding follows the same rounding rule. Native folding uses exactness
proofs that preserve the caller's floating-point environment.

The SIMD intrinsics construct, reinterpret, and operate on `V128` and the
integer and floating-point lane types. Wasm uses `v128` locals, x86-64 uses
SSE2, AArch64 uses Advanced SIMD, and RV64 uses RVV 1.0. Native targets keep
vectors in registers when their homes fit and their values do not cross calls,
and use 16-byte stack homes for the rest. Parallel copies preserve vector loop
variables on backedges. Baseline targets extract `F16x8` lanes as `F32`.
The compiler fully unrolls eligible unit-step counted loops with up to eight
iterations. It vectorizes zero-based `U8` sum, AND, OR, and XOR reductions over
immutable strings, with a scalar remainder over the checked range.
The `-fp16` target suffix enables packed half-precision arithmetic on Wasm,
x86-64, AArch64, and RV64. Those targets require engine support for the Wasm
FP16 proposal, AVX-512 FP16 with VL, the AArch64 FP16 extension, or RV64 Zvfh,
respectively.

The backend brackets foreign calls with the runtime's entry and exit gates.
It emits checks for integer division by zero, signed integer division overflow,
and failing assertions. The checks remain live when their result is discarded.

Conditionals and short-circuit Boolean operators are lowered to control-flow
blocks on the tape. Scalar joins use Wasm locals, and eligible joins use
`select`. The native targets emit branches and use conditional moves or
selects for eligible joins. Mutable locals use SSA values across branch joins, `while` loops,
`break`, and `continue`. Edge transfers read their inputs before writing
destinations, so mutually dependent loop variables can exchange values.
Early returns restore the scratch frame. Functions declared `recursive` use
the runtime's recursion depth hooks, including mutual calls.

Type aliases resolve before bodies are checked. Growable arrays support all
scalar/float/narrow/target-int types, `String`, scalar/`String` element
references, and fixed-layout inline aggregates (structs, enums, tuples) with
literal construction, indexing, assignment, length, `for` loops, and `push`.
Non-native structs may own multiple `Array<T>` fields with deep-copy value
semantics. `&items` borrows an array view and `&items[i]` borrows a scalar or
`String` element. Element references can be passed to `ref_get` and `ref_set`,
stored in growable arrays, and used after their owner grows. Calls copy owned
arrays and array-owning structs and pass borrowed handles by value. `u32_pair`,
`u32_low`, and `u32_high` lower to the same word operations used by aggregate
layout.

Immutable strings and fixed `[U8; N]` arrays support literals, `.len`,
indexing, and `null` checks. The compiler stores source ranges for literals
and streams their headers and payloads into a dedicated Wasm data segment.
Raw bytes copy directly from the source window. Escaped and listed bytes use
one source checkpoint per 256 decoded bytes so constant reads can seek near
their index. Dynamic reads retain null and bounds checks.

Structs and enum payloads can nest structs, enums, and tuples with two to four
scalar fields. Layout resolution handles forward declarations and aliases.
Scalar fields preserve their bits in storage, including floats. Arguments are
copied into a call-scoped scratch frame and results use caller-owned slots.
Field reads can forward SSA values or use offsets into an existing object.
The compiler tracks which nested copies need storage and retains the checked
allocations. Aggregate values can also flow through conditionals, mutable
locals, and match results.

Generic structs, enums, and transparent aliases accept up to six type
parameters. Applied types can nest, including adjacent `>>` closers.
The compiler interns each concrete type by its declaration and argument IDs
and resolves its layout once. Qualified constructors use an expected type
when supplied and can infer type arguments from field and payload types.
Later fields can use the types inferred from earlier initializers.
Generic functions specialize on demand from explicit `name::<Type>(...)`
arguments, value arguments, and expected result types. They share the
ordinary call ABI, and the compiler keeps at most 256 routine specializations
per module by default (configurable `1..65536` via `--max-specializations=N` or
`--profile=large`). An opt-in recursive specialization can invoke itself using
the same runtime recursion guard as a non-generic routine.

`value.method(arg)` resolves `Type::method` in the receiver's type namespace
first (unwrapping `&T` and `&Array<T>`, with
automatic `T` ↔ `&T` receiver aliasing) before falling back to the free
function `method(value, arg)`. The receiver is evaluated before the remaining
arguments. Dot calls support generic inference and explicit type arguments, such
as `value.method::<U32>(arg)`, and use the same ownership rules as other calls.
File-private `local` declarations isolate helpers, constants, statics, and types
to their declaring source file.

Exhaustive `match` supports scalar cases and nested tuple, struct, and enum
patterns. Comma-separated alternatives bind the same names and types. An
arm guard runs once after the first matching alternative, and an unguarded
pattern must cover any case a guard can reject. Standalone `value is Pattern`
produces a Boolean. In `if value is Pattern(binding) && test(binding)`, the
binding is available to the guard and the then block. Named patterns can
omit fields with `...`. Variant predicates carry facts about the tested SSA
value through conditionals and short-circuit Boolean operators. A failed
payload test alone does not disprove the variant. The compiler uses these
facts to fold redundant tag tests. DCE drops unused pattern field reads and
copies introduced for alternative bindings before emitting runtime calls.

Recursive enum layouts can include generic instantiations and structs.
Inline fields use fixed offsets, and layout back edges through an enum
store immutable snapshots in the checked arena. A recursive value can
cross a call without retaining its source scratch frame. Pattern matching
checks the enclosing tag before following a boxed payload path.

`just check-self-host-native` runs `build/dewtest self-host-native`, checking
multi-function modules, a 32 MiB comment workload that crosses source windows,
and a 4,096-term expression, writing its report to
`build/self-host-measurements.json`. `just check-self-host-rebuild` runs
`build/dewtest self-host-native` and `build/dewtest self-host-wasm` (using
Wasmtime, Binaryen, and `wat2wasm`), verifying the output formats and saving
artifacts under `build/self-rebuild/`. `just check-self-host-native-rebuild`
also links the Dew-generated object via `build/dewlink`, rebuilds all outputs
with that executable, runs the native probes, and checks native floating-point
effects. The GitHub workflow runs those comparisons with Dew-generated
executables across target runners and saves elapsed time and peak RSS. It also
executes the baseline SIMD, nested aggregate, generic type and function,
growable-array, and dot-call fixtures on each native runner and under Wasmtime.
