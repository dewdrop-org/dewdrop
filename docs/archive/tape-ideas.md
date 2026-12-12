# Tape Optimization Ideas & Completed Audit Archive

This archive holds lower-priority or speculative optimization ideas moved out of [`docs/tape-optimization-todo.md`](../tape-optimization-todo.md), along with a concise record of the completed `2026-11-30` optimization audit (`c70845d0`) and historical self-build budget milestones.

---

## Parked & Speculative Ideas

These ideas remain intentionally parked because they carry high implementation/verification complexity, unclear profitability under Dewdrop's linear compile-time and peak-RSS budgets, or narrow benchmark applicability:

- **General Partial Redundancy Elimination (PRE) with edge compensation** *(remaining from #10)*: Beyond shared-arm total integer ops and small-diamond wrapping products, full PRE requires inserting compensating SSA computations and new phis on missing predecessor edges with profitability limits.
- **Automatic straight-line SLP vectorization of scalar fields and memory lanes** *(remaining from #27)*: Current straight-line SIMD handles 4-lane `U32x4` repacks (vector+vector and vector+broadcast). Automatically discovering and grouping arbitrary adjacent scalar record fields or loads requires an extent-proof and pack/extract/spill cost model.
- **Full iterative known-bits dataflow across loops** *(remaining from #04)*: Dew currently tracks known-zero and known-one bits along expression dependencies to depth 4 rather than running a full cross-loop lattice fixpoint.
- **General dead-store elimination across arbitrary joins and loops** *(remaining from #16)*: Fresh two-arm forward-join overwrites, copy forwarding, and copy trimming are implemented; range-aware reaching-write elimination across general CFGs and loops is parked.
- **Interprocedural growable-array owner/borrow alias summaries** *(remaining from #17)*: Same-block length reuse, set-to-get forwarding, and disjoint fresh-owner tracking through views/refs are implemented; carrying array facts across arbitrary user helper calls needs a whole-module alias/effect summary.
- **Bounded loop-termination proofs and object-specific memory effect summaries** *(remaining from #28)*: Acyclic private scalar functions and transitive calls to total routines are summarized; proving general private loops terminate and tracking per-object memory invalidation remain parked.
- **Multi-array and non-unit-step loop versioning** *(remaining from #23)*: Zero-start unit-step single-input loops are versioned with a fast path and checked fallback; cloning loops with multiple array extents or non-unit strides is parked to avoid code-size bloat.
- **Higher-factor target-costed partial loop unrolling** *(remaining from #24)*: Factor-of-2 unrolling and odd/runtime peeling under body/live-value budgets are implemented; larger unroll factors require per-architecture I-cache and register-pressure models.
- **General multi-argument and cross-call value specialization** *(remaining from #31)*: Small nonrecursive `U32` first-argument literal dispatch helpers are specialized (budget: 2 clones/routine, 16/module); broader specialization risks code bloat without profile guidance.
- **General Wasm expression-tree stackification and multi-use `local.tee`** *(remaining from #34)*: The Wasm planner keeps up to 3 pending integer producers on the operand stack and emits `local.tee` for immediate first-operand consumers; deeper arbitrary-tree stackification is parked.
- **Region-copy initializer scalarization in forward joins** *(remaining from #15)*: Nonescaping scratch handles at two-arm forward joins promote up to 8 scalar field phis; region-copy initializers keep their existing lowering.

---

## Completed 2026-11-30 Optimization Audit (`c70845d0`)

All 43 items from the original Goose-bootstrap vs. self-hosted Dew optimization audit were implemented and verified across bootstrap parity, native self-rebuild, and the Wasmtime fixed point (note: the Goose Stage-0 bootstrap in the former `compiler/` directory was later retired after `v0.1.0`):

### Correctness, Front-End Parity, and Verifier Support

| Item | Summary of Completed Change |
| --- | --- |
| Native FP effects | Target-aware effect classification preserves observable native FP/SIMD/hardware-FP16 exception flags (e.g. `divsd` setting MXCSR `0x4` on discarded division) while keeping zero-trip loops clean. |
| `Option` / `Result` prelude | Global implicit prelude declarations aligned across project boundaries with local shadowing support. |
| No-value result syntax | `Unit` and `()` return spellings aligned with bare early returns and empty tuple probes. |
| Free-function dot calls | First-parameter method calls (`value.f(arg)` -> `f(value, arg)`, including generics) ratified on `2026-12-08`. |
| Guarded private-call division | Exact scalar caller facts specialized `safe_divide(84, 2)` to constant `42` while preserving traps on conflicting/zero inputs. |
| Dominating nonnull check | Removed duplicate null check and trap on `value.len` after dominating `value == null` test. |
| Checked-tape & lowering verifier | Added dominating and multi-path guard proofs, branch-edge nonnull/nonzero/bounds facts, final-predecessor dominance recomputation, and edge/phi type verification. |

### Scalar, Control Flow, Memory, Loops, SIMD, Calls, and Lowering (Items 01–36)

| # | Optimization | Completed Scope |
| --- | --- | --- |
| 01 | Word construction/projection folding | Folds `low(pair(a,b))`, `high(pair(a,b))`, and `pair(low(x), high(x))` through aliases while preserving discarded traps. |
| 02 | Wrapping integer combining/cancellation | Folds constant add/mul/AND/OR/XOR chains at 8-, 32-, and 64-bit widths. |
| 03 | Revisit users after aliasing | Forward tape revisit folds expressions like `p ^ q` once operands resolve to aliases. |
| 04 | Known-zero / known-one bits | Two-mask bit tracking (depth 4 in Dew) eliminates redundant masks, disjoint comparisons, and switches eligible signed compares to unsigned. |
| 05 | Edge-sensitive integer ranges | Refines signed/unsigned intervals from comparisons and assertions; eliminates redundant nested compares and nonzero-divisor checks (excluding mixed-order `signed_less`). |
| 06 | Constant division/remainder | Signed and unsigned power-of-two divisions/remainders lower to bias + shift sequences (single shift when proven nonnegative). |
| 07 | Dominance-scoped CSE | Reuses total integer operations across dominating regions of structured CFGs (`fixtures/ssa-followups.dew`). |
| 08 | Late call-fact executable edges | Replays affected packed tapes when late return facts resolve comparisons, branches, or loop bounds, refreshing reachability. |
| 09 | Branch threading & phi composition | Routes exact incoming forward edges past pure equality joins and composes multi-value forwarding moves (including 2-slot swaps). |
| 10 | Common branch work & limited PRE | Factors shared-arm total integer ops and hoists repeated wrapping products before small diamonds. |
| 11 | Broadened if-conversion | Converts diamonds up to 2 total integer ops per arm to Wasm `select` / x86-64 `cmove`, preserving checked/FP execution conditions. |
| 12 | Scalar & enum match lowering | Balanced trees for sparse `U32` cases, range-check+add for contiguous runs, 64-bit packed lookup for small irregular ranges, Wasm `br_table` for wider dense matches, shared tag projections. |
| 13 | Immutable sequence length/load CSE | Reuses dominating immutable header length and payload byte loads by `(owner, index)`. |
| 14 | Separate checks from discardable reads | Drops unused immutable payload reads while keeping the first null/bounds trap. |
| 15 | Scratch field promotion | Forwards pre-branch fields and promotes up to 8 scalar field phis across two-arm forward joins. |
| 16 | Dead stores & region-copy forwarding | Traces/forwards fresh record words through fixed-range copies, discards unobserved copies, trims copies to demanded ranges, adds mutable struct fields and two-arm overwrite elimination. |
| 17 | Growable-array alias & length facts | Same-block length reuse, set-to-get forwarding through views, and disjoint fresh-owner preservation across non-aliasing runtime calls. |
| 18 | Append-only root facts | Same-root reservation proofs through aliases/joins and initializer forwarding (former bootstrap verifier/folder). |
| 19 | Private-call aggregate copy reduction | Tail-position caller-destination construction and contiguous read-range copy trimming for fresh scratch arguments. |
| 20 | Terminate at proven failing guards | Emits exact trap at original site, retains preceding effects, and prunes unreachable continuation/imports. |
| 21 | Loop-invariant code motion | Hoists up to 4 invariant wrapping integer ops (including across nested control) and the first invariant checked byte load from loop headers. |
| 22 | Affine induction & empty loops | Eliminates finite empty signed/unsigned loops (with wraparound checks) and strength-reduces wrapping scaled indices in small unit-step loops. |
| 23 | Loop-wide bounds & versioning | Proves `i < bytes.len >> shift` and enclosing `count < bytes.len` bounds, plus versions bounded zero-start unit-step loops over one immutable byte input. |
| 24 | Partial unrolling & peeling | Unrolls small loops by factor 2 and peels odd/runtime-bound counts under body/live-value budgets. |
| 25 | Wider & predicate SIMD reductions | Vectorizes `count_x` (`i8x16.eq` / SSE2 `pcmpeqb` / NEON `cmeq` / RVV `vcpop.m`), widening `u32_from_u8` sums, constant nonzero starts, and dual-pass multi-reductions. |
| 26 | SIMD lane simplification | Forwards `extract(splat/pack/replace)`, drops overwritten replacements, projects demanded lanes through arithmetic and two-arm joins, and folds constant reinterprets. |
| 27 | Straight-line SIMD vectorization | Repacks 4 matching `U32x4` lane-wise operations (vector+vector or vector+broadcast) into single vector ops. |
| 28 | Private-function effect summaries | Summarizes acyclic total scalar routines (including transitive total calls) for dead-call removal, repeated-call CSE, and length-fact preservation. |
| 29 | Budgeted private-function inlining | Inlines total straight-line arithmetic helpers and wrappers up to 4 operations. |
| 30 | Private argument facts & ABI trimming | Trims arbitrary unused scalar parameter ordinals and solves/propagates exact scalar caller facts through non-inlined forwarding routines. |
| 31 | Value specialization | Specializes small nonrecursive `U32` first-argument literal dispatch helpers (budget: 2/routine, 16/module). |
| 32 | Transitive scratch-frame inference | Propagates scratch requirements through private calls to omit redundant mark/restore pairs on pure scalar chains. |
| 33 | Phi home coalescing & move scheduling | Skips identity moves, dependency-orders small scalar move groups with cycle temp, and shares forward-join phi homes with single-use producers. |
| 34 | Wasm expression stackification | Keeps up to 3 pending integer producers on the stack and emits `local.tee` for immediate first-operand consumers. |
| 35 | Native comparison-branch fusion | Fuses adjacent single-use integer comparisons directly into x86-64/AArch64 conditional branches without Boolean homes. |
| 36 | Dead-row compaction & tape packing | Compacts retired-loop dead rows, packs tape rows with 4-bit width tags + escape table, reuses cache entries in place for Wasm bodies, strips dead parser metadata, and streams packed Wasm bytes. |

---

## Historical Self-Build Budget Milestones

During the `2026-11-30` tuning campaign on Linux x86-64 (Ryzen 7 8845HS, compiling the then-current self-host source to Wasm), a sequence of memory and packing optimizations brought peak RSS and wall time under the former `<100 ms` / `<1,700,000 bytes` self-build budget:

| Milestone (`2026-11-30`) | Mechanism | Pinned Median Wall Time | Max Peak RSS |
| --- | --- | ---: | ---: |
| Pre-RSS tuning (post-compaction) | Initial dead-row compaction on retired loops | 98.65 ms | 3,880 KiB |
| Non-copy array growth + halfword pair packing | In-place mapping growth avoids 2 MiB THP copy spike; 700 cached tapes `1,263,068 → 1,018,376` bytes | 98.51 ms | 2,140 KiB |
| In-place Wasm body reuse | Decoded cache entry holds encoded Wasm body directly (0 overflow bytes on self-build) | 98.32 ms | 1,884 KiB |
| Strip parser metadata after parse | Clears binding/snapshot/loop-context payloads in cached and pending return-fact tapes | 97.22 ms | 1,756 KiB |
| Adaptive source window sizing | 8 KiB windows for small imports, 32 KiB for entry and large imports | 99.01 ms | 1,628 KiB |
| Direct packed Wasm emission | Streams directly through packed byte writer, removing word-per-byte staging buffer | 98.25 ms | 1,628 KiB (pinned) / 1,692 KiB (unpinned) |
| Variable-width words + inlined thread key | 0/1/2/4-byte word packing in tape cache; inlined Linux x86-64 thread-key read | ≤ 93.96 ms max (50 runs) | 1,662,976 bytes |
| Separated scratch metadata + 4 KiB output staging | Separates scratch-slot metadata from backing storage; 4 KiB compiler output buffers | 92.72 ms (pinned) / 90.50 ms (unpinned) | 1,695,744 bytes |
| 4-bit row width-tag packing + escape table | Encodes common row width patterns in 4 bits; omits dead parser metadata fields | 94.67 ms (50 pinned runs) | 1,687,552 bytes |

For subsequent production Dew runtime benchmarks (revised `150 ms` / `2,000,000 bytes` release budgets) and 40-file scaling measurements, see [`docs/runtime.md#performance-measurements`](../runtime.md#performance-measurements) and [`docs/retained-tape-scaling.md`](../retained-tape-scaling.md).
