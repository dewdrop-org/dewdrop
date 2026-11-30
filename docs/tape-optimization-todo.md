# Dewdrop tape optimization TODO

This checklist captures the optimization audit of revision `c70845d0`. Goose's bootstrap optimizer starts at `fold_function`. The self-hosted Dew compiler distributes optimization across tape construction, control simplification, canonicalization, return facts, and home planning. The audit verified selected gaps by inspecting emitted Wasm and running one native floating-point probe. Priority reflects implementation cost, applicability, and observed code generation. Speedups remain to be benchmarked. [Goose pipeline](../compiler/folding.goose#L592) · [Dew pipeline](../self_host/module.dew#L569) · [Dew tape layout](../self_host/scalar_tape.dew#L1)

## Correctness bug

- [x] **Preserve observable native floating-point effects in the self-host.** Compile `export fn fp_discard(x:F64,y:F64)->U32 { x / y; 1u32 }` to x86-64 with each compiler. Call it with `1.0` and `0.0` after clearing MXCSR exception flags and masking exceptions. Both versions returned `1` in the audit. Goose emitted `divsd` and set the divide-by-zero flag. Dew discarded the divide and left the flag clear. The probe used inert scratch-frame hooks to isolate the arithmetic. Add a regression test and give tape operations a target-aware effect classification that liveness, CSE, and speculation share. Audit scalar arithmetic, comparisons, SIMD arithmetic, and FP16 conversions against the host floating-point contract. [Dew purity classification](../self_host/scalar_tape.dew#L260) · [Goose discard rules](../compiler/folding.goose#L428) · [Native floating-point contract](dew-syntax.md#L515)

  2026-11-30. The x86-64 Dew probe now emits `divsd` and sets MXCSR flag `0x4` on discarded division. The signaling-NaN comparison, SIMD division, and private call in a one-trip loop also match Goose. The zero-trip loop leaves flags clear. Native scalar comparison and arithmetic, SIMD arithmetic, and hardware FP16 lane conversions are observable. Scalar negation, reinterpretation, ordinary lane transfers, and software half widening use bit operations. Bootstrap parity, native rebuild, and the Wasmtime fixed point passed. The median native-to-Wasm self-build took 67.47 ms before and 68.53 ms after across 13 interleaved runs per compiler.

## Front-end compatibility bugs found by the swarm

These analyzer findings reproduce with the `c70845d0` compilers targeting Wasm.

- [x] **Align availability of `Option` and `Result`.** In a `.dew` file, use `let n: Option<U32> = Option::Some(42);` inside `pub fn main() -> U32` and return the payload with `match n { Some(value) => value; None => 0; }`. The Goose bootstrap injects the enum, and its Wasm program returns 42. The Dew compiler rejects the unresolved type. `Result<U32, U32>` and `Result::Ok(42)` exhibit the same difference. Resolve the prelude contract and cover it with a test for both compilers. [Bootstrap prelude](../compiler/parser.goose#L425)

  2026-11-30. The shared profile follows the bootstrap prelude, pending owner ratification. Both reproducers previously failed in Dew at byte 34 and now return 42 in both engines. Each compiler emits exactly its own existing output for the equivalent explicit declaration. The existing match lowerings differ in their final discriminant test. Bootstrap parity, native rebuild, and the Wasmtime fixed point passed. The 13-run self-build median took 66.93 ms before and 68.36 ms after.

- [x] **Align no-value function result syntax.** Compile `fn touch() -> Unit { }` followed by `pub fn main() -> U32 { touch(); 42 }`. The Goose bootstrap accepts the program, and its Wasm program returns 42. The Dew compiler rejects the declaration. Replacing `Unit` with `()` still succeeds in Goose and fails in Dew. Add paired coverage for the result spellings. [Dew type parsing](../self_host/type_syntax.dew)

  2026-11-30. Dew originally rejected `Unit` at byte 14 and `()` at byte 15. Both now emit byte-exact Goose Wasm and return 42. The early bare return and explicit empty tuple probes also return 42. Bootstrap parity, native rebuild, and the Wasmtime fixed point passed. The 13-run self-build median took 68.14 ms before and 68.21 ms after.

- [x] **Align free-function dot-call resolution.** Declare `fn biased(x: U32, y: U32) -> U32 { x + y }` and return `value.biased(2u32)` from `main` with `value` set to `40u32`. The Dew compiler accepts the call, and its Wasm program returns 42. The Goose bootstrap reports `unknown instance method` at `biased`. Add a cross-compiler check that distinguishes free-function dot calls from inherent methods. [Dot-call fixture](../fixtures/dot-calls.dew)

  2026-11-30. The shared profile uses positional free-function calls, pending owner ratification. Dew previously returned 42 for the dot call and now rejects it at `biased`, matching Goose's rejection. Goose's inherent `impl U32` probe still returns 42. Dew's separate inherent-method parser gap is open. In Dew the positional spelling emits the same bytes as the former shorthand. Bootstrap parity, native rebuild, and the Wasmtime fixed point passed. The 13-run self-build median took 68.54 ms before and 68.83 ms after.

## Analyzer output-parity gaps found by the swarm

These two inputs produced different artifact bytes in the Goose bootstrap and Dew compiler on Wasm and x86-64. They give small reproducers for the optimization work below.

- [ ] **Preserve private-call argument facts for guarded division.** Use `fn safe_divide(value: U32, divisor: U32) -> U32 { if divisor != 0u32 { value / divisor } else { 0u32 } }` with one call, `safe_divide(84u32, 2u32)`. Goose specializes the helper to return 42. Dew emits the general function and retains a redundant zero check on the guarded path. Both programs return 42. This exercises items 05 and 30. [Goose module facts](../compiler/module_flow.goose) · [Goose guard proofs](../compiler/effect_proofs.goose)

- [ ] **Reuse a dominating nonnull check for byte-sequence length.** Use `fn safe_length(value: String) -> U32 { if value == null { 0u32 } else { value.len } }` and call `safe_length("x")`. Goose removes the implicit null check before the length read. Dew emits a second null check and trap on the nonnull path. This exercises item 14. [Goose guard proofs](../compiler/effect_proofs.goose) · [Dew byte-sequence lowering](../self_host/byte_sequences.dew)

## Verifier support

- [ ] **Verify dominating proofs for transformed checked operations.** The Goose verifier expects adjacent guard, length, address, and load rows for checked byte accesses, and adjacent guards for integer division. Its lowering verifier reconstructs expected rewrites per original row. Retain type, dominance, liveness, and effect checks while allowing a transformed operation to cite a dominating proof. Verify the proof on all executable paths, including first entries into loops. This supports code motion, partial redundancy elimination, and loop versioning. The first group of local rewrites can mostly use stable row IDs and aliases in the existing lowering view. [Checked memory and division](../compiler/verify.goose#L131) · [Lowering verification](../compiler/folding.goose#L547)

  2026-11-30. Implemented the local lowering group. A removed guard cites a retained guard by original row ID. Verification checks its dominance in the full CFG, its trap kind, and its live canonical operands. The commuted-sum divisor probe went from two checks to one in Goose, produced byte-exact Dew Wasm, and preserved the division-by-zero trap. Bootstrap parity, native rebuild, and the Wasmtime fixed point passed. The 13-run medians were 67.60 → 68.48 ms for the Dew self-build and 51.46 → 53.16 ms for bootstrap compiling the same full source. Proofs for moved memory/address rows, predecessor-specific proofs without a single dominating guard, and CFG transformations such as loop versioning still need verification support.

## Scalar values and control flow

- [x] **01. Fold word construction and projection in both directions.** Rewrite `low(pair(a,b))` to `a`, `high(pair(a,b))` to `b`, and `pair(low(x),high(x))` to `x`, including through aliases. Keep observable evaluation of discarded components. Both compilers currently build and extract a word for `u32_high(u32_pair(a,b))`, a pattern used in the self-host's token and span handling. [Dew word lowering](../self_host/scalar_wasm.dew#L69) · [Goose folding](../compiler/folding.goose#L290)

  2026-11-30. Both compilers removed all 16 word-building and projection instructions in the combined probe and emitted byte-exact Wasm. Execution preserved the selected result, the 64-bit round trip, and the division-by-zero trap in a discarded component. Bootstrap parity, native rebuild, and the Wasmtime fixed point passed. The 13-run self-build median took 67.40 ms before and 67.08 ms after.

- [x] **02. Combine and cancel wrapping integer expressions.** Combine constants in add, multiply, AND, OR, and XOR chains. Handle `(x+3)+5`, `(x+y)-y`, `(a^b)^b`, and `(a&m1)&m2` using the actual 8-, 32-, or 64-bit width. The first two examples currently emit both arithmetic instructions in both compilers. [Goose peepholes](../compiler/peepholes.goose#L5) · [Dew peepholes](../self_host/scalar_tape.dew#L52)

  2026-11-30. The seven-function probe went from 17 to 7 arithmetic and bitwise instructions and its Wasm was byte-exact across compilers. Runtime tests covered wrapping at all three widths. The initial candidate diverged on `let p=Plain::{x:a+1}; p.x+5` because Dew forwarded the field while parsing. The committed rewrite folds producers formed in the current expression and preserves exact parity on that fixture. Bootstrap parity, native rebuild, and the Wasmtime fixed point passed. The 13-run self-build median took 69.06 ms before and 69.11 ms after.

- [ ] **03. Revisit users when operands become aliases.** Use a bounded user worklist after CSE or phi simplification, so `p ^ q` folds once both operands resolve to the same value. Goose finishes common-phi aliasing after its dominating-expression walk. Dew canonicalizes rows after eager arithmetic lowering. [Goose alias planning](../compiler/value_rewrites.goose#L139) · [Dew canonicalization](../self_host/scalar_tape.dew#L178)

- [ ] **04. Track known-zero and known-one bits.** Extend Goose's possible-one masks to two masks, propagate them through joins, and use them in value and branch simplification. Use the facts for `(x | 8) != 0`, disjoint-mask equality, redundant `& 255`, signed/unsigned equivalences, and repeated `U8` normalization where the producer guarantees clean high bits. Both compilers currently emit the OR and comparison in the first example. [Goose bit analysis](../compiler/folding.goose#L322) · [Dew byte normalization](../self_host/scalar_tape.dew#L835)

- [ ] **05. Add edge-sensitive integer ranges.** Refine signed and unsigned intervals on comparisons and successful assertions, merge facts conservatively, and widen at loop headers. Feed ranges into ordinary Boolean folding, match reachability, nonzero-divisor proofs, and bounds checks. Both compilers currently emit the inner comparison in `if x < 8 { if x < 16 { … } }` for `U32`. [Goose branch proofs](../compiler/effect_proofs.goose#L119) · [Goose flow lattice](../compiler/flow.goose#L1)

- [ ] **06. Extend constant division and remainder reductions.** Build on existing unsigned power-of-two rewrites. Lower eligible signed power-of-two quotients with a sign-dependent bias and arithmetic shift to preserve truncation toward zero. Use nonnegative range facts to omit the bias. Both compilers currently emit `i32.div_s` for `x / 8`. Consider multiply-high and shift sequences for other constants where profitable. Preserve zero and signed-overflow behavior. [Goose division rules](../compiler/peepholes.goose#L27) · [Dew division lowering](../self_host/scalar_tape.dew#L90)

- [ ] **07. Add dominance-scoped CSE to Dew.** Inherit available expressions from dominators and remove them on subtree exit. Start with total integer operations. In the audited product diamond, Goose emits one multiply and Dew emits two. Use the existing fixture as a shape regression. [Dew block-local availability](../self_host/scalar_tape.dew#L190) · [Goose dominator walk](../compiler/value_rewrites.goose#L51) · [Product fixture](../fixtures/ssa-followups.dew)

- [ ] **08. Propagate executable edges in Dew after late call facts arrive.** Feed late exact return values back through comparisons, branches, and loop bounds. Simplify executable edges and refresh callee reachability before final emission. Keep executing any call with observable effects. [Late fact materialization](../self_host/return_facts.dew#L129) · [Dew control simplification](../self_host/control.dew#L416) · [Goose executable-edge solver](../compiler/flow.goose#L109)

- [ ] **09. Thread branches using incoming facts and compose edge arguments.** Bypass a branch whose direction is known from a particular predecessor. Compose phi transfers across forwarding blocks that permute inputs. Preserve simultaneous assignment for swaps and backedges. [Goose empty-block forwarding](../compiler/flow.goose#L233) · [Dew empty-block forwarding](../self_host/control.dew#L256)

- [ ] **10. Eliminate partial redundancy and common branch work.** Share identical total computations across arms where legal. If a join recomputes a value available from only one predecessor, consider computing it on the missing edge. Start with integer expressions and apply a profitability limit. [Current dominating-expression reuse](../compiler/value_rewrites.goose#L40)

- [ ] **11. Broaden if-conversion.** Allow a small budget of total integer operations in otherwise eligible diamonds, such as `if flag { x+1 } else { x-1 }`. Use select or conditional move where profitable. Preserve the execution conditions of checked loads, calls, and native FP operations. [Goose diamond filter](../compiler/wasm_cfg.goose#L14) · [Dew diamond filter](../self_host/control.dew#L307)

- [ ] **12. Lower scalar and enum matches to shared decision trees or switches.** Use jump tables or Wasm `br_table` for suitable dense cases, balanced trees for sparse cases, and shared tests or projections for repeated tags and paths. Preserve first-match semantics, guard order, and tag checks before boxed payload access. [Goose match construction](../compiler/control.goose#L343) · [Dew match construction](../self_host/match.dew#L595) · [Dew variant facts](../self_host/match.dew#L70)

## Memory, checks, and aggregates

- [ ] **13. Value-number immutable sequence lengths and byte loads.** Key a length by immutable owner and a byte load by owner and index. Reuse the value from a dominating successful access. Both compilers currently emit two header reads and two byte reads for `s[i] ^ s[i]`. [Goose immutable extent recognition](../compiler/effect_proofs.goose#L29) · [Dew byte access lowering](../self_host/byte_sequences.dew#L211)

- [ ] **14. Separate observable checks from discardable reads.** Drop an unused immutable payload read once nullness, bounds, and lifetime are established. After load reuse and XOR folding, `s[i] ^ s[i]` should keep the required check and return zero without reading the payload. Preserve the first failing access. [Goose discard rules](../compiler/folding.goose#L428) · [Dew active memory operations](../self_host/scalar_tape.dew#L273)

- [ ] **15. Promote nonescaping scratch fields across blocks.** Extend Goose's single-block, original-handle forwarding into one SSA value per field with phis at joins. Extend Dew's local projections and materialization logic to keep fields scalar through more joins. Preserve checked allocations and effectful initializers. [Goose slot analysis](../compiler/folding.goose#L16) · [Dew materialization](../self_host/records.dew#L195)

- [ ] **16. Eliminate overwritten stores and forward through region copies.** Track reaching writes by field or word range. Delete stores overwritten on every path before observation, forward copied fields from known sources, and trim region copies to observed ranges. Account for overlap, shared handles, and snapshot lifetime. [Goose slot compaction](../compiler/folding.goose#L93) · [Dew region copies](../self_host/records.dew#L207)

- [ ] **17. Track growable-array aliases and length effects.** Summarize which owner or view a service reads, writes, grows, or exposes. Reuse lengths, forward a set to a later get, and preserve facts across disjoint calls. Account for the fact that setting the element at the current length can grow the array. [Dew array lowering](../self_host/arrays.dew#L62) · [Runtime set behavior](../runtime/checked.zig#L399)

- [ ] **18. Exploit append-only root facts in Goose.** Carry successful reservation facts for IDs and their roots through copies and joins. Forward initialized fields of fresh records where legal. Keep logical root, ID, and field facts distinct from native address validity. [Current adjacent record-base reuse](../compiler/effect_proofs.goose#L251) · [Record verification](../compiler/verify.goose#L86)

- [ ] **19. Reduce aggregate copy traffic across private calls.** Pass just the fields a private callee needs, and construct eligible results directly into a caller-owned destination. Account for aliasing and preserve observable scratch-capacity failures independently of whether payload copies are needed. [Dew argument copies](../self_host/scalar_wasm.dew#L424) · [Dew result slots](../self_host/scalar_wasm.dew#L508) · [Object allocation](../runtime/checked.zig#L268)

- [ ] **20. End a path at a proven failing guard.** Emit the correct trap at its original point, retain all preceding effects, and mark later operations and return contributions unreachable. Check the recorded trap reason for each guard class. [Goose guard rewriting](../compiler/folding.goose#L360) · [Runtime trap reasons](../runtime/checked.zig#L356)

## Loops and SIMD

- [ ] **21. Add general loop-invariant code motion.** Hoist invariant wrapping arithmetic, verified address components, and proven-safe immutable reads. Build on the dedicated immutable-byte-bound hoists. Work that can fail requires a must-execute proof or guarded entry to preserve zero-trip behavior. [Goose byte-bound hoist](../compiler/loop_rewrites.goose#L183) · [Dew byte-bound hoist](../self_host/loop_rewrites.dew#L137)

- [ ] **22. Analyze affine induction variables and remove finite empty loops.** Recognize starts, steps, comparisons, and exit values beyond the current unit-step shape. Both compilers retain a loop for the unsigned counter `i=0; while i<n { i=i+1 }; i`. Prove termination and replace its result with `n`. Where profitable, turn repeated `base+i*stride` calculations into an incremented offset. Check wraparound and inclusive comparisons at the maximum value. [Goose matcher](../compiler/loop_rewrites.goose#L56) · [Dew matcher](../self_host/loop_rewrites.dew#L258)

- [ ] **23. Prove loop-wide bounds and version loops when needed.** Discharge checks for accesses such as `s[i]` and `s[i+1]` using one induction range. A failed dynamic fast-path precondition should run the original loop so earlier iterations and the first trap remain observable. [Existing offset proof](../compiler/effect_proofs.goose#L105) · [Existing exact-index loop proof](../self_host/loop_rewrites.dew#L163)

- [ ] **24. Add partial unrolling and peeling under a code-size budget.** Extend the existing full unrolling of eligible constant-trip loops up to eight iterations. Cover larger and runtime trip counts, prologue and remainder iterations, and facts that become available after module propagation. Account for body cost and register pressure when selecting a factor. [Goose full unroller](../compiler/loop_rewrites.goose#L106) · [Dew full unroller](../self_host/loop_rewrites.dew#L55)

- [ ] **25. Vectorize wider and predicate byte reductions.** Build on the zero-based `U8` sum, AND, OR, and XOR recognizer. Start with the fixture's `count_x` and its `U32` accumulator. Cover widening sums, nonzero starts, and multiple reductions over the same immutable input. Exercise empty, short, exact-vector, and remainder lengths. [Current reduction matcher](../self_host/loop_rewrites.dew#L189) · [Count fixture](../fixtures/simd-loops.dew#L129)

- [ ] **26. Simplify SIMD lanes and track demanded lanes.** Forward integer `extract(splat(x), k)` and `extract(replace(v,k,x), k)` to `x` where types and lane widths permit. Remove overwritten replacements and unused pack lanes while retaining independently observable operand evaluation. Both compilers currently emit splat and extract in the `U32` probe. Give FP16 conversion cases separate rules for bits and native FP effects. [Dew pack lowering](../self_host/simd.dew#L102) · [Goose vector IR](../compiler/vector_ir.goose#L38)

- [ ] **27. Vectorize independent straight-line scalar operations.** Group same-width operations on adjacent data into vectors after field and load forwarding. Target fixed-size records and manually unrolled code. Require proven extents and account for pack, extract, and spill costs. [Goose vector operations](../compiler/model.goose#L116) · [Existing loop vectorizer](../compiler/loop_rewrites.goose#L207)

## Calls and module analysis

- [ ] **28. Infer private-function effects, traps, and termination.** Distinguish total arithmetic leaves from functions that may allocate, mutate a borrow, invoke foreign code, change native FP state, trap, or diverge. Use summaries for dead-call elimination, repeated-call reuse, and precise memory invalidation. Both compilers retain `mix(x)` in `mix(x); x` when the private helper only computes `x * 7`. [Goose call discard policy](../compiler/folding.goose#L436) · [Dew effect collection](../self_host/module.dew#L475)

- [ ] **29. Add budgeted private-function inlining.** Start with single-block leaves and one-call wrappers, substitute their tape into the caller, then simplify values and guards. Use bounded summaries or selectively reread small callees in the streaming Goose compiler. Use the existing packed-body representation in Dew. [Goose summaries](../compiler/module_flow.goose#L1) · [Dew body storage](../self_host/module.dew#L506)

- [ ] **30. Port private argument facts and dead-parameter trimming to Dew.** Start with scalar arguments and follow demand through forwarding routines. Retain effects from argument evaluation after removing an ABI slot. Keep the ABI at exposed boundaries. [Goose argument demand](../compiler/argument_flow.goose#L44) · [Goose parameter facts](../compiler/module_flow.goose#L93) · [Dew call lowering](../self_host/scalar_wasm.dew#L508)

- [ ] **31. Specialize private bodies by argument values.** Create bounded clones when conflicting caller constants would otherwise merge to unknown. A helper called with two constant mode values can drop the mode branch in each clone. Require a meaningful simplification and enforce a module clone budget. Value specialization complements generic type specialization. [Goose module solver](../compiler/module_flow.goose#L133) · [Dew generic routines](../self_host/generic_routines.dew)

- [ ] **32. Infer transitive scratch-frame requirements.** Propagate scratch requirements through private calls so scalar helper chains can omit redundant marks and restores. Keep observable export-entry checks, callback boundaries, and recursion depth behavior. [Goose scratch proof](../compiler/effect_proofs.goose#L261) · [Dew frame planning](../self_host/scalar_tape.dew#L753)

## Lowering and compiler cost

- [ ] **33. Coalesce phi homes and schedule only necessary moves in Dew.** Share a home with a noninterfering incoming value. Emit acyclic transfers in dependency order and use a temporary to break cycles. Dew currently stages transfers in registers or on the stack. Reuse the approach from Goose's cycle-aware scheduler. [Dew native transfers](../self_host/native_tape.dew#L38) · [Goose copy scheduler](../compiler/native.goose#L46)

- [ ] **34. Stackify larger Wasm expression trees.** Extend the one-pending-value planners to handle independent subtrees such as `(a+b)*(c+d)`. Use `local.tee` when the stack consumer is immediate and later uses need a local. Verify stack discipline at branches, calls, and effect boundaries. [Goose Wasm planner](../compiler/wasm_values.goose#L49) · [Dew Wasm planner](../self_host/scalar_tape.dew#L501)

- [ ] **35. Fuse single-use integer comparisons with Dew native branches.** Emit native comparisons and condition-code branches directly when a Boolean feeds only the branch. Use Goose's x86-64 and RISC lowering as a reference. [Dew native branch](../self_host/native_tape.dew#L94) · [Goose comparison fusion](../compiler/native.goose#L132) · [Goose RISC lowering](../compiler/risc_lowering.goose#L226)

- [ ] **36. Compact dead Dew rows before caching large bodies.** After offset-sensitive rewrites, remove eligible tombstones and remap row offsets, control links, phi transfers, aliases, and the frame insertion point. Measure cached-body size, compiler RSS, and self-rebuild time separately from generated-program performance. [Loop tombstones](../self_host/loop_rewrites.dew#L20) · [Packed-body writer](../self_host/module.dew#L506)

## Suggested implementation order

Fix the native FP bug before expanding CSE, speculation, or dead-code elimination. Start the optimization work with word and SIMD lane simplification (01 and 26), revisiting users after aliasing (03), immutable-load reuse (13 and 14), and dominance-scoped CSE in Dew (07). Integer ranges (05) and private-function effect summaries (28) support several larger loop, memory, and call changes. Complete the verifier work before introducing transformations that rely on moving checked operations or reusing nonadjacent proofs.
