# Dewdrop Tape Optimization TODO

Active optimization backlog for the self-hosted Dew compiler's direct-to-SSA retained tape ([`self_host/10_frontend/scalar_tape.dew`](../self_host/10_frontend/scalar_tape.dew), [`self_host/40_driver/module.dew`](../self_host/40_driver/module.dew)).

> **Historical audit & parked ideas:** All 43 checklist items from the original `2026-11-30` parity and optimization audit (`c70845d0`, items 01–36 plus correctness, front-end, and verifier items) are complete. Parked/speculative optimization ideas, the completed audit summary, and historical Linux x86-64 self-build budget milestones live in [`docs/archive/tape-ideas.md`](archive/tape-ideas.md). Current wall-time and peak-RSS scaling baselines live in [`docs/retained-tape-scaling.md`](retained-tape-scaling.md) and [`docs/perf/compile-time-baseline.md`](perf/compile-time-baseline.md).
>
> **Pass invariant:** Every pass that scans or rewrites SSA tape rows must preserve the parallel debug side-table (`self_host/00_schema/debug_tape.dew` / `debug_side_remap`, extracted from `OP_DEBUG` post-normalization; see [`self_host/00_schema/ir_opcodes.dew`](../self_host/00_schema/ir_opcodes.dew)) so `--opt=release --debug-info=full` emits byte-identical `.text` to `--opt=release`. Measure compile-time impact with `build/dewdrop-dew --time-passes[=detail|folded]`.

---

## (1) Active Scaling Blockers

Work required to keep compile time and peak RSS strictly linear as `self_host/` and user packages grow (Linux x86-64 release target: ~150 ms median wall time and < 2 MiB peak RSS for the full self-hosted compiler):

- [ ] **Cheap physical row compaction and replay-cache sharing.**
  Physical dead-row compaction currently runs only on bodies with retired loops because an eager full-module scan regressed self-build wall time (`94.76 → 102.09 ms`), and bodies retained for late call-fact replay keep their pre-compaction layout. Extend dead-row compaction and prefix/suffix replay sharing so large functions and multi-file modules shrink cached tape memory without adding full-tape rescans.
  - Files: [`self_host/40_driver/module.dew`](../self_host/40_driver/module.dew), [`self_host/10_frontend/loop_rewrites.dew`](../self_host/10_frontend/loop_rewrites.dew), [`self_host/20_midend/return_facts.dew`](../self_host/20_midend/return_facts.dew), [`runtime/driver/layout.md`](../runtime/driver/layout.md)

- [ ] **Guard against super-linear per-pass work on large functions and high routine counts.**
  Keep optimization and scheduling passes linear in tape rows and bounded by strict local budgets so large single functions and 16,384-routine packages maintain linear wall-time and RSS curves. Verify scaling regressions with `scripts/benchmark_retained_tapes.py` and `--time-passes`.
  - Files: [`self_host/10_frontend/scalar_tape.dew`](../self_host/10_frontend/scalar_tape.dew), [`self_host/10_frontend/range_proofs.dew`](../self_host/10_frontend/range_proofs.dew), [`self_host/20_midend/seg_liveness.dew`](../self_host/20_midend/seg_liveness.dew), [`self_host/30_backends/x86_schedule.dew`](../self_host/30_backends/x86_schedule.dew)

- [ ] **Close the native self-build emitter wall-time gap (recover `< 250 ms` → `~150 ms` self-build).**
  The Dew-rebuilt native compiler meets fixed-point and peak-RSS budgets and eliminated verified $O(N^2)$ spikes (PR-08) and dead forward emitters (Wave 2a, `1d6bc4ec`), but remaining linear per-pass constant factor, stack-home spills, and uninlined freestanding helper calls keep full 70-file self-build time above the ~150 ms target (see [`docs/perf/compile-time-baseline.md`](perf/compile-time-baseline.md) and [`docs/runtime.md#performance-measurements`](runtime.md#performance-measurements)). Continue linear pass-fusion, spill reduction across the 3 native 4-phase backward emitters, and inlining small hot freestanding runtime helpers in `runtime/checked/` and `runtime/driver/`.
  - Files: [`self_host/30_backends/native_tape.dew`](../self_host/30_backends/native_tape.dew), [`self_host/30_backends/x86_abi.dew`](../self_host/30_backends/x86_abi.dew), [`self_host/30_backends/x86_peepholes.dew`](../self_host/30_backends/x86_peepholes.dew), [`self_host/30_backends/x86_backward.dew`](../self_host/30_backends/x86_backward.dew), [`self_host/30_backends/aarch64_backward.dew`](../self_host/30_backends/aarch64_backward.dew), [`self_host/30_backends/rv64_backward.dew`](../self_host/30_backends/rv64_backward.dew)

- [ ] **Preserve peak-RSS headroom during module-array growth.**
  Avoid resident-memory spikes when large compiler tables grow (e.g. holding both old and new mappings resident during copy or triggering 2 MiB transparent huge page backing on Linux). Maintain comfortable headroom below the 2,000,000-byte peak-RSS budget across the full self-host build.
  - Files: [`self_host/40_driver/module.dew`](../self_host/40_driver/module.dew), [`runtime/checked/layout.md`](../runtime/checked/layout.md), [`docs/retained-tape-scaling.md`](retained-tape-scaling.md)

---

## (2) High-Impact Benchmark Passes

Targeted codegen and SSA-tape passes with high expected payoff on runtime benchmarks and generated binary quality (carried forward from the completed `c70845d0` audit):

- [ ] **Budgeted multi-block / CFG private-function inlining** *(follow-up to #29)*.
  Current inlining handles total straight-line arithmetic leaves and wrappers up to 4 operations plus 1-level self-inlining for recursive routines ([`self_host/20_midend/recur_opt.dew`](../self_host/20_midend/recur_opt.dew)). Adding bounded tape splicing for small general control-flow helpers and hot freestanding runtime leaves eliminates call overhead in inner loops and exposes downstream constant folding and guard elimination.
  - Files: [`self_host/40_driver/module.dew`](../self_host/40_driver/module.dew), [`self_host/10_frontend/scalar_tape.dew`](../self_host/10_frontend/scalar_tape.dew), [`self_host/20_midend/recur_opt.dew`](../self_host/20_midend/recur_opt.dew)

- [ ] **Interference-aware phi coalescing and native register allocation** *(follow-up to #33)*.
  Loop-depth (`10^depth`) spill weighting in [`self_host/20_midend/seg_liveness.dew`](../self_host/20_midend/seg_liveness.dew), Belady's MIN / 4-phase backward emission across x86-64/AArch64/RV64, and forward-join single-use producer sharing are in place; loop-backedge phis and multi-predecessor joins still emit avoidable moves and stack spills. Track interference across incoming edges to coalesce loop/join phi homes and reduce stack-home traffic (validate with `-Dspills=true` and `-Dclobber=true`).
  - Files: [`self_host/30_backends/native_tape.dew`](../self_host/30_backends/native_tape.dew), [`self_host/20_midend/seg_liveness.dew`](../self_host/20_midend/seg_liveness.dew), [`self_host/30_backends/native_machine.dew`](../self_host/30_backends/native_machine.dew), [`self_host/30_backends/x86_backward.dew`](../self_host/30_backends/x86_backward.dew), [`self_host/30_backends/aarch64_backward.dew`](../self_host/30_backends/aarch64_backward.dew), [`self_host/30_backends/rv64_backward.dew`](../self_host/30_backends/rv64_backward.dew)

- [ ] **Guarded-entry LICM for checked addresses and immutable reads** *(follow-up to #21)*.
  Shared mid-end LICM/IVSR ([`self_host/20_midend/native_ssa_opt.dew`](../self_host/20_midend/native_ssa_opt.dew)) hoists invariant wrapping integer operations and affine induction products across nested loops, and [`self_host/10_frontend/loop_rewrites.dew`](../self_host/10_frontend/loop_rewrites.dew) hoists the first invariant checked byte load from a loop header. Adding guarded-entry / must-execute proofs allows hoisting invariant checked address computations and immutable reads out of loop bodies while preserving zero-trip behavior and first-trap order.
  - Files: [`self_host/20_midend/native_ssa_opt.dew`](../self_host/20_midend/native_ssa_opt.dew), [`self_host/10_frontend/loop_rewrites.dew`](../self_host/10_frontend/loop_rewrites.dew), [`self_host/10_frontend/range_proofs.dew`](../self_host/10_frontend/range_proofs.dew)

- [ ] **Native dense jump tables and shared nested match projections** *(follow-up to #12)*.
  Wasm emits `br_table` for dense `U32` literal matches too wide for 64-bit packed lookup, while native backends still fall back to balanced decision trees; nested enum payload projections are not yet shared across guarded arms. Emitting native jump tables and sharing nested payload projections speeds up lexers, parsers, and bytecode dispatch loops.
  - Files: [`self_host/10_frontend/match.dew`](../self_host/10_frontend/match.dew), [`self_host/30_backends/x86_peepholes.dew`](../self_host/30_backends/x86_peepholes.dew), [`self_host/30_backends/aarch64_backward.dew`](../self_host/30_backends/aarch64_backward.dew), [`self_host/30_backends/rv64_backward.dew`](../self_host/30_backends/rv64_backward.dew)

- [ ] **Scalarized private aggregate ABI and loop-carried scratch field promotion** *(follow-ups to #15, #19)*.
  Tail-position destination forwarding, contiguous-range argument copy trimming, CFG liveness-based last-use `OP_OBJECT_COPY` elision ([`self_host/10_frontend/copy_elision.dew`](../self_host/10_frontend/copy_elision.dew)), and two-arm forward-join scalar field phis (up to 8 fields) are in place. Passing demanded scalar fields directly across non-tail private calls and promoting nonescaping loop-carried scratch handles to SSA phis eliminates remaining checked copy traffic in tight loops while preserving observable scratch-exhaustion traps.
  - Files: [`self_host/10_frontend/records.dew`](../self_host/10_frontend/records.dew), [`self_host/10_frontend/copy_elision.dew`](../self_host/10_frontend/copy_elision.dew), [`self_host/30_backends/scalar_wasm.dew`](../self_host/30_backends/scalar_wasm.dew), [`self_host/30_backends/native_tape.dew`](../self_host/30_backends/native_tape.dew)

- [ ] **Multiply-high constant division and broader affine address strength reduction** *(follow-ups to #06, #22)*.
  Signed and unsigned power-of-two divisions already lower to shift/bias sequences, first-class `OP_U64_MUL_HI` / `OP_I64_MUL_HI_S` opcodes exist in [`self_host/00_schema/ir_opcodes.dew`](../self_host/00_schema/ir_opcodes.dew), and shared IVSR handles common unit-step affine indices. Adding target-costed multiply-high + shift lowering for non-power-of-two constant divisors and broader `base + i * stride` strength reduction accelerates numeric, hashing, and codec loops while preserving zero and signed-overflow traps.
  - Files: [`self_host/10_frontend/scalar_tape.dew`](../self_host/10_frontend/scalar_tape.dew), [`self_host/20_midend/native_ssa_opt.dew`](../self_host/20_midend/native_ssa_opt.dew), [`self_host/10_frontend/loop_rewrites.dew`](../self_host/10_frontend/loop_rewrites.dew)

- [ ] **Single-pass fused multi-reduction SIMD loops** *(follow-up to #25)*.
  Vectorized byte reductions (`U8` sum/AND/OR/XOR, predicate counts, widening `u32_from_u8` sums, constant nonzero starts) currently emit separate vector passes when a loop computes multiple reductions over the same immutable input. Fusing compatible reductions into one vector pass halves memory reads in scanning and checksum kernels.
  - Files: [`self_host/30_backends/byte_reduction.dew`](../self_host/30_backends/byte_reduction.dew), [`self_host/10_frontend/loop_vector_reduction.dew`](../self_host/10_frontend/loop_vector_reduction.dew), [`fixtures/simd-loops.dew`](../fixtures/simd-loops.dew)
