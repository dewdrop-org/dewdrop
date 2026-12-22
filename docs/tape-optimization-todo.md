# Dewdrop Tape Optimization TODO

Active optimization backlog for the self-hosted Dew compiler's direct-to-SSA retained tape ([`self_host/10_frontend/scalar_tape.dew`](../self_host/10_frontend/scalar_tape.dew), [`self_host/40_driver/module.dew`](../self_host/40_driver/module.dew)).

> **Historical audit & parked ideas:** All 43 checklist items from the original `2026-11-30` parity and optimization audit (`c70845d0`, items 01–36 plus correctness, front-end, and verifier items) are complete. Parked/speculative optimization ideas, the completed audit summary, and historical Linux x86-64 self-build budget milestones live in [`docs/archive/tape-ideas.md`](archive/tape-ideas.md). Current wall-time and peak-RSS scaling baselines live in [`docs/retained-tape-scaling.md`](retained-tape-scaling.md) and [`docs/perf/compile-time-baseline.md`](perf/compile-time-baseline.md).
>
> **Pass invariant:** Every pass that scans or rewrites SSA tape rows must preserve the parallel debug side-table (`self_host/00_schema/debug_tape.dew` / `debug_side_remap`, extracted from `OP_DEBUG` post-normalization; see [`self_host/00_schema/ir_opcodes.dew`](../self_host/00_schema/ir_opcodes.dew)) so `--opt=release --debug-info=full` emits byte-identical `.text` to `--opt=release`. Measure compile-time impact with `build/dewdrop-dew --time-passes[=detail|folded]`.

---

## (1) Active Scaling Blockers

Work required to keep compile time and peak RSS strictly linear as `self_host/` and user packages grow (Linux x86-64 release target: ~150 ms median wall time and < 2 MiB peak RSS for the full self-hosted compiler):

- [ ] **Cheap physical row compaction and replay-cache sharing.**
  PR #203 added dead-row compaction, removed `OP_ARG_LINK` chains from `OP_MEM_LOAD`/`OP_MEM_STORE` (cutting C/unsafe memory tape rows by 50–66%), and unpaired `OP_SELECT` into a single SSA row. Remaining work: extend replay-cache prefix/suffix sharing and eager full-module compaction without regressing self-build wall time.
  - Files: [`self_host/40_driver/module.dew`](../self_host/40_driver/module.dew), [`self_host/10_frontend/loop_rewrites.dew`](../self_host/10_frontend/loop_rewrites.dew), [`self_host/20_midend/return_facts.dew`](../self_host/20_midend/return_facts.dew), [`runtime/driver/layout.md`](../runtime/driver/layout.md)

- [ ] **Guard against super-linear per-pass work on large functions and high routine counts.**
  Keep optimization and scheduling passes linear in tape rows and bounded by strict local budgets so large single functions and 16,384-routine packages maintain linear wall-time and RSS curves. Verify scaling regressions with `just check-compile-budget` and `--time-passes`.
  - Files: [`self_host/10_frontend/scalar_tape.dew`](../self_host/10_frontend/scalar_tape.dew), [`self_host/10_frontend/range_proofs.dew`](../self_host/10_frontend/range_proofs.dew), [`self_host/20_midend/seg_liveness.dew`](../self_host/20_midend/seg_liveness.dew), [`self_host/30_backends/x86_schedule.dew`](../self_host/30_backends/x86_schedule.dew)

- [ ] **Close the native self-build emitter wall-time gap across the 98-file compiler.**
  The Dew-rebuilt native compiler meets fixed-point and peak-RSS budgets and eliminated verified $O(N^2)$ spikes (PR-08) and dead forward emitters (Wave 2a, `1d6bc4ec`), while `self_host/` has grown to 99 files (adding the C99 frontend, `--prove` verifier, and `language_soundness.dew`; see [`docs/perf/compile-time-baseline.md`](perf/compile-time-baseline.md) and [`docs/runtime.md#performance-measurements`](runtime.md#performance-measurements)). Continue linear pass-fusion, spill reduction across the 3 native 4-phase backward emitters, and inlining small hot freestanding runtime helpers in `runtime/checked/` and `runtime/driver/`.
  - Files: [`self_host/30_backends/native_tape.dew`](../self_host/30_backends/native_tape.dew), [`self_host/30_backends/x86_abi.dew`](../self_host/30_backends/x86_abi.dew), [`self_host/30_backends/x86_peepholes.dew`](../self_host/30_backends/x86_peepholes.dew), [`self_host/30_backends/x86_backward.dew`](../self_host/30_backends/x86_backward.dew), [`self_host/30_backends/aarch64_backward.dew`](../self_host/30_backends/aarch64_backward.dew), [`self_host/30_backends/rv64_backward.dew`](../self_host/30_backends/rv64_backward.dew)

- [ ] **Preserve peak-RSS headroom during module-array growth.**
  PR #205 landed the Linux `compiler_host` slab policy (`16 KiB` min slab, `1.25×` growth above `1 MiB`, `MADV_NOHUGEPAGE` at `>= 2 MiB`, per-class retention caps `4/2/1/0`) and a 64 KiB Wasm artifact buffer. Continue tracking resident-memory headroom under `just check-compile-budget` as `self_host/` grows.
  - Files: [`self_host/40_driver/module.dew`](../self_host/40_driver/module.dew), [`runtime/checked/layout.md`](../runtime/checked/layout.md), [`docs/retained-tape-scaling.md`](retained-tape-scaling.md)

---

## (2) High-Impact Benchmark Passes

Targeted codegen and SSA-tape passes with high expected payoff on runtime benchmarks and generated binary quality (carried forward from the completed `c70845d0` audit):

- [ ] **Budgeted multi-block / CFG private-function inlining** *(follow-up to #29)*.
  PR #200 landed Tape IR inlining + `mem2reg.dew`, and PR #205 unified Wasm Tape IR inlining with `native_inline_candidate` (including freestanding runtime helpers), alongside 1-level recursive self-inlining ([`self_host/20_midend/recur_opt.dew`](../self_host/20_midend/recur_opt.dew)). Remaining work: extend bounded tape splicing to more general multi-block CFG helpers in inner loops.
  - Files: [`self_host/40_driver/module.dew`](../self_host/40_driver/module.dew), [`self_host/10_frontend/scalar_tape.dew`](../self_host/10_frontend/scalar_tape.dew), [`self_host/20_midend/recur_opt.dew`](../self_host/20_midend/recur_opt.dew), [`self_host/30_backends/wasm_opt.dew`](../self_host/30_backends/wasm_opt.dew)

- [ ] **Interference-aware phi coalescing and native register allocation** *(follow-up to #33)*.
  Loop-depth (`10^depth`) spill weighting in [`self_host/20_midend/seg_liveness.dew`](../self_host/20_midend/seg_liveness.dew), Belady's MIN / 4-phase backward emission across x86-64/AArch64/RV64, unused Home 0 reclamation (`HOME_GP_TAG`, PR #201), AArch64 volatile-leaf & `fmov xH, dN` homes (PR #204), and Wasm linear-scan fixed-home local coalescing (`wasm_opt.dew`, PR #205) are in place. Remaining work: track interference across multi-predecessor loop/join phis on native targets to cut residual moves and stack spills (validate with `--warn-spills` and `--verify-clobber`).
  - Files: [`self_host/30_backends/native_tape.dew`](../self_host/30_backends/native_tape.dew), [`self_host/20_midend/seg_liveness.dew`](../self_host/20_midend/seg_liveness.dew), [`self_host/30_backends/native_machine.dew`](../self_host/30_backends/native_machine.dew), [`self_host/30_backends/x86_backward.dew`](../self_host/30_backends/x86_backward.dew), [`self_host/30_backends/aarch64_backward.dew`](../self_host/30_backends/aarch64_backward.dew), [`self_host/30_backends/rv64_backward.dew`](../self_host/30_backends/rv64_backward.dew)

- [ ] **Guarded-entry LICM for checked addresses and immutable reads** *(follow-up to #21)*.
  Shared mid-end LICM/IVSR ([`self_host/20_midend/native_ssa_opt.dew`](../self_host/20_midend/native_ssa_opt.dew)), [`self_host/10_frontend/loop_rewrites.dew`](../self_host/10_frontend/loop_rewrites.dew), and kernel-verified `--prove` fact promotion ([`self_host/20_midend/proof_opt_bridge.dew`](../self_host/20_midend/proof_opt_bridge.dew), `RUNTIME_SVC_PROVEN_BOUNDS_BIT`, PR #206) handle invariant wrapping integer ops, affine IVs, and proven bounds elision. Remaining work: guarded-entry / must-execute proofs for hoisting general checked addresses and immutable reads while preserving zero-trip and first-trap order.
  - Files: [`self_host/20_midend/native_ssa_opt.dew`](../self_host/20_midend/native_ssa_opt.dew), [`self_host/10_frontend/loop_rewrites.dew`](../self_host/10_frontend/loop_rewrites.dew), [`self_host/10_frontend/range_proofs.dew`](../self_host/10_frontend/range_proofs.dew)

- [ ] **Native dense jump tables and shared nested match projections** *(follow-up to #12)*.
  Wasm emits `br_table` for dense `U32` literal matches and PR #204 added binary-search `switch` lowering in `dew cc`, while general Dew native matches still use decision trees and nested enum payload projections are not yet shared across guarded arms. Emitting native dense jump tables and sharing nested payload projections speeds up lexers, parsers, and bytecode dispatch loops.
  - Files: [`self_host/10_frontend/match.dew`](../self_host/10_frontend/match.dew), [`self_host/30_backends/x86_peepholes.dew`](../self_host/30_backends/x86_peepholes.dew), [`self_host/30_backends/aarch64_backward.dew`](../self_host/30_backends/aarch64_backward.dew), [`self_host/30_backends/rv64_backward.dew`](../self_host/30_backends/rv64_backward.dew)

- [ ] **Scalarized private aggregate ABI and loop-carried scratch field promotion** *(follow-ups to #15, #19)*.
  Tail-position destination forwarding, contiguous-range argument copy trimming, CFG liveness-based last-use `OP_OBJECT_COPY` elision ([`self_host/10_frontend/copy_elision.dew`](../self_host/10_frontend/copy_elision.dew)), and two-arm forward-join scalar field phis (up to 8 fields) are in place. Passing demanded scalar fields directly across non-tail private calls and promoting nonescaping loop-carried scratch handles to SSA phis eliminates remaining checked copy traffic in tight loops while preserving observable scratch-exhaustion traps.
  - Files: [`self_host/10_frontend/records.dew`](../self_host/10_frontend/records.dew), [`self_host/10_frontend/copy_elision.dew`](../self_host/10_frontend/copy_elision.dew), [`self_host/30_backends/scalar_wasm.dew`](../self_host/30_backends/scalar_wasm.dew), [`self_host/30_backends/native_tape.dew`](../self_host/30_backends/native_tape.dew)

- [ ] **Multiply-high constant division and broader affine address strength reduction** *(follow-ups to #06, #22)*.
  Power-of-two divisions lower to shift/bias sequences, `OP_U64_MUL_HI` / `OP_I64_MUL_HI_S` exist in [`self_host/00_schema/ir_opcodes.dew`](../self_host/00_schema/ir_opcodes.dew), and PR #204 implemented Hacker's Delight multiply-high constant **unsigned 32-bit** division on AArch64 (keeping `sdiv`/`udiv`+`msub` for signed div and remainders after M1 benchmarks showed those were 11–20% slower). Remaining work: target-costed multiply-high constant division on x86-64/RV64/64-bit and broader `base + i * stride` strength reduction.
  - Files: [`self_host/10_frontend/scalar_tape.dew`](../self_host/10_frontend/scalar_tape.dew), [`self_host/20_midend/native_ssa_opt.dew`](../self_host/20_midend/native_ssa_opt.dew), [`self_host/10_frontend/loop_rewrites.dew`](../self_host/10_frontend/loop_rewrites.dew)

- [ ] **Single-pass fused multi-reduction SIMD loops** *(follow-up to #25)*.
  Vectorized byte reductions (`U8` sum/AND/OR/XOR, predicate counts, widening `u32_from_u8` sums, constant nonzero starts) currently emit separate vector passes when a loop computes multiple reductions over the same immutable input. Fusing compatible reductions into one vector pass halves memory reads in scanning and checksum kernels.
  - Files: [`self_host/30_backends/byte_reduction.dew`](../self_host/30_backends/byte_reduction.dew), [`self_host/10_frontend/loop_vector_reduction.dew`](../self_host/10_frontend/loop_vector_reduction.dew), [`fixtures/simd-loops.dew`](../fixtures/simd-loops.dew)
