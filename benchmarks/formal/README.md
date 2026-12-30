# Dewdrop Formal Verification Benchmarks

Cross-language benchmark suite comparing Dewdrop's first-class prove-only verifier (`dewdrop-dew --prove-only` on `.dew` and `.lean`, plus `dew prove`) against leading formal verification toolchains and Lean 4 kernel checkers on **34 exact-equivalent and kernel benchmarks** (18 core formal benchmarks + all 9 standalone benchmarks from [Leap](https://github.com/zksecurity/leap) + 7 non-duplicate standalone benchmarks from [Leaner](https://github.com/Uncharted-Intelligence/leaner)) spanning 9 verification classes:

| # | Case | Class | Property Verified |
| --- | --- | --- | --- |
| 01 | `01_clamp_bounds` | `contract` | `lo <= hi => lo <= clamp_u32(x, lo, hi) <= hi` |
| 02 | `02_checked_div_safety` | `contract` | Division-by-zero freedom & quotient upper bound (`a <= 1000, 1 <= b <= 100 => a / b <= 1000`) |
| 03 | `03_minmax_relational` | `contract` | Relational `min_u64`/`max_u64` bounds (`m <= a && m <= b`, `m >= a && m >= b`) |
| 04 | `04_array_sum_loop` | `loop` | Loop invariant (`i <= len`), array bounds safety, and termination (`decreases len - i`) |
| 05 | `05_find_first_loop` | `loop` | Search loop invariant, early return, termination, and `idx <= len` postcondition |
| 06 | `06_gcd_termination` | `loop` | Euclidean GCD strict modulo termination (`decreases b`) |
| 07 | `07_bmc_ascii_disjoint` | `bmc` | Exhaustive 256-state ASCII digit/letter disjointness (`0..255`) |
| 08 | `08_bmc_bitmask_cover` | `bmc` | Exhaustive 4096-state bitmask-cover soundness (`y >= x && ((y + 1) & y) == 0`) |
| 09 | `09_concrete_fib_proof` | `concrete` | Executable concrete specification checks (`fib(0..30)`) |
| 10 | `10_neg_bad_postcondition` | `negative` | Broken postcondition (`a <= 100, b <= 100 => a + b <= 50`): must be **refuted** |
| 11 | `11_abs_diff_bounds` | `contract` | Symmetric unsigned absolute difference (`abs_diff(a, b) == abs_diff(b, a)` & upper bound) |
| 12 | `12_ring_poly_identity` | `algebra` | Polynomial / ring algebraic identity (`(a + b)^2 == a^2 + 2ab + b^2`) |
| 13 | `13_bv_xor_swap` | `bitvec` | Bitvector XOR-swap involution (`(a ^ b) ^ b == a`, `(a ^ b) ^ a == b`) & De Morgan |
| 14 | `14_binary_search_bounds` | `loop` | Overflow-safe binary search (`lo + (hi - lo) / 2`) bounds safety, termination & `idx <= len` |
| 15 | `15_bmc_popcount_bound` | `bmc` | Exhaustive 4096-state SWAR popcount range & zero-iff soundness (`0..4095`) |
| 16 | `16_concrete_gcd_lcm` | `concrete` | Executable concrete Euclidean GCD & LCM specification checks |
| 17 | `17_neg_overflow_midpoint` | `negative` | Classic broken midpoint `(lo + hi) / 2` U32 overflow bug: must be **refuted** |
| 18 | `18_neg_oob_index` | `negative` | Off-by-one out-of-bounds array index (`xs[xs.length]`): must be **refuted** |
| 19 | `19_leap_borrow` | `contract` | Leap slice (`Borrow.lean`): 4-limb subtraction carry/borrow equivalence (`borrow = 1 ↔ a < b`) |
| 20 | `20_leap_enumeration` | `concrete` | Leap slice (`Enumeration.lean`): bounded 128-element digit enumeration (`resolve_max_zero`) |
| 21 | `21_leap_trace` | `concrete` | Leap slice (`Trace.lean`): KoalaBear field (`p = 2130706433`) 258-step repeated squaring trace certificate |
| 22 | `22_leap_probe` | `kernel` | Leap slice (`Probe.lean`): kernel conversion probe-after-miss & repeated-head avoidance (`probeAfterMiss`, `probeRepeatedHead`) |
| 23 | `23_leap_tail` | `kernel` | Leap slice (`Tail.lean`): 2100-deep `passNat` call-chain tail conversion (`tailEq`) |
| 24 | `24_leap_probe_depth` | `kernel` | Leap fixture (`ProbeDepth.lean`): predecessor-chain conversion depth control (`depthControl`, `depthControlSwapped`) |
| 25 | `25_leap_same_head` | `kernel` | Leap regression (`SameHead.lean`): exponential `2^13` binary-tree same-head conversion (`checkTree`) |
| 26 | `26_leap_same_head_body` | `kernel` | Leap regression (`SameHeadBody.lean`): structure-projected `2^13` binary-tree same-head conversion (`SameHeadBody.checkBody`) |
| 27 | `27_leap_same_head_stuck` | `kernel` | Leap regression (`SameHeadStuck.lean`): stuck-recursor `2^13` binary-tree same-head conversion (`checkTree`) |
| 28 | `28_leaner_list_reverse` | `inductive` | Leaner example (`lists.lean` / `simp`): list length & `List.reverse` involution (`xs.reverse.reverse = xs`) |
| 29 | `29_leaner_nat_parity` | `algebra` | Leaner tactics (`m13`): inductive parity of consecutive naturals (`n * (n + 1) % 2 = 0`) |
| 30 | `30_leaner_mod_linear` | `contract` | Leaner tactics (`m5`, `m6`): modular congruence (`n % 4 = 3 => n % 2 = 1`) & linear system (`a + b = 10, a - b = 2 => a = 6`) |
| 31 | `31_leaner_aux_chain` | `kernel` | Leaner proof terms (`aux32`): 32-deep `as_aux_lemma` auxiliary declaration & replay chain (`aux_chain_32`) |
| 32 | `32_leaner_classical_em` | `kernel` | Leaner corpus (`classical`): classical excluded middle (`∀ p : Prop, p ∨ ¬p := Classical.em p`) & `Classical.choice` tracking |
| 33 | `33_leaner_wide_inductive` | `kernel` | Leaner kernel test (`kernel_wide_parameters.lean`): 16-parameter & dependent recursive inductive constructors (`Wide`, `DependentWide`) |
| 34 | `34_leaner_reduction_rules` | `kernel` | Leaner kernel test (`kernelReductionRules.lean`): 8-ary polymorphic, dependent `Fin`, pair-projection & opaque kernel reduction rules |

## Included Language Equivalents

| Directory | Verifier | Invocation (prove-only / verify-only) |
| --- | --- | --- |
| `dew/` | Dewdrop (`--prove-only` & `dew prove`) | `build/dewdrop-dew --prove-only <file.dew>` / `build/dew prove --no-auto-stdlib <file.dew>` |
| `lean/` | Dewdrop (Lean 4) (`--prove-only --prove-strict`) | `build/dewdrop-dew --prove-only --prove-strict <file.lean>` (runs `lean/` directly via Dewdrop's native Lean 4 frontend) |
| `blood/` | Blood (`blood check`) | `blood --db <empty-dir> check` (compile-time `const` evaluation + `requires`/`ensures` contract & checked-arithmetic verification; covers 9/18 exact finite-domain and concrete cases) |
| `clever/` | [CleverLang](https://github.com/cleverlang/cleverlang) (`clever prove`) | `clever prove <file.clvr> --cache <empty-dir> -o <tmp.proofs.json>` (native kernel + CaDiCaL LRAT / Lean 4 for nonlinear `%`, `*`) |
| `dafny/` | Dafny | `dafny verify --verification-time-limit 30 <file.dfy>` |
| `verus/` | Verus (Rust) | `verus <file.rs>` |
| `kani/` | Kani (Rust) | `kani <file.rs>` |
| `lean/` | Lean 4 | `lean <file.lean>` |
| `leaner/` | [Leaner](https://github.com/Uncharted-Intelligence/leaner) (`Leaner (Lean 4)`) | `leaner/current/bin/lean <file.lean>` (patched Lean 4.35.0 distribution with kernel/runtime fast paths & PGO; runs `lean/` directly) |
| `leap/` | [Leap](https://github.com/zksecurity/leap) (`Leap (Lean 4)`) | `leap` (`front/bin/lean <file.lean>` with isolated cold `HOME` cache) |
| `slean/` | [slean](https://github.com/vjeux/slean) (pure-Rust Lean 4 drop-in) | `slean <file.lean>` (runs `lean/` directly) |
| `leap/` | [Leap Kernel](https://github.com/zksecurity/leap/tree/main/kernel) (`leap-kernel`) | `leap-kernel < <build/benchmarks/formal/bee_lean/file.ndjson>` (safe-Rust verified Lean 4 kernel; runs on Linux x86-64, macOS ARM64, and Linux RISC-V 64) |
| `bee_lean/` | [bee-lean](https://github.com/ma4ypic4y/bee-lean) (Lean 4 kernel export checker) | `bee-lean <build/benchmarks/formal/bee_lean/file.ndjson>` (auto-exported via `leanexport` from `lean/`) |
| `doppio/` | [Doppio](https://leanprover.github.io/doppio/) (verified x86-64 asm Lean 4 kernel checker) | `doppio <build/benchmarks/formal/bee_lean/file.ndjson>` (auto-exported via `leanexport` from `lean/`) |
| `rocq/` | [Rocq Prover](https://rocq-prover.org/) (formerly Coq) | `rocq compile -q -noglob -o <tmp/Bench_*.vo> <tmp/Bench_*.v>` (`Corelib`-only proofs) |
| `cbmc/` | CBMC (C) | `cbmc --bounds-check --div-by-zero-check [--unwind N --unwinding-assertions] <file.c>` |
| `frama_c/` | Frama-C / WP (C + ACSL) | `frama-c -wp -wp-rte -wp-prover alt-ergo,z3 <file.c>` |

## Reports

- **Linux x86-64 (AMD Ryzen 7 8845HS):** [`RESULTS.md`](RESULTS.md)
- **macOS ARM64 (Apple M1 MacBook Air):** [`RESULTS_MACOS_AARCH64.md`](RESULTS_MACOS_AARCH64.md)
- **Linux RISC-V 64 (StarFive VisionFive 2 JH7110):** [`RESULTS_RISCV64.md`](RESULTS_RISCV64.md)
- **Large-Scale Lean 4 Corpora (`FLT`, `lean-openssl`, `lean-bench` on `slean 1.29.0` vs Lean 4 + `dew lean` diagnostics):** [`slean_corpus/RESULTS.md`](slean_corpus/RESULTS.md)

## Running

```sh
# List all benchmarks and detected verifiers on this machine
python3 benchmarks/formal/run_formal_benchmarks.py --list

# Run all installed verifiers + full self_host --prove-only --prove-strict and write RESULTS.md
just bench-formal

# Compare specific installed verifiers (e.g., Dewdrop vs Dewdrop Lean 4 vs Blood vs Doppio vs Rocq vs Lean 4 vs slean vs bee-lean vs CleverLang vs Verus vs Dafny vs CBMC)
python3 benchmarks/formal/run_formal_benchmarks.py \
    --lang dew --lang dew_lean --lang blood --lang clever --lang dafny --lang verus \
    --lang lean --lang slean --lang bee_lean --lang doppio --lang rocq --lang cbmc \
    --runs 7 --warmup 1 --include-self-host --report

# Measure Blood alone and merge cleanly into existing RESULTS.md columns
python3 benchmarks/formal/run_formal_benchmarks.py \
    --lang blood --runs 7 --warmup 1 --merge-existing --report
```

## Methodology Notes

- **Cold prove-only latency:** Every run spawns a fresh verifier process with zero codegen where supported (`dewdrop-dew --prove-only`, `dew prove`, `blood --db <empty-dir> check`, `clever prove`, `dafny verify`, `verus`, `kani`, `lean`, `leaner`, `leap`, `slean`, `leap-kernel`, `bee-lean`, `doppio`, `rocq compile`, `cbmc`, `frama-c -wp`).
- **Peak RSS:** Measured per process with `/usr/bin/time -f %M`.
- **Verdict enforcement:** Positive cases (`01`–`09`, `11`–`16`) must pass verification; negative cases (`10_neg_bad_postcondition`, `17_neg_overflow_midpoint`, `18_neg_oob_index`) must fail verification (for Dewdrop: exit `4` with `[REFUTED]` or `[UNDECIDED]`; for Blood: non-zero exit with `invalid_const_expression:` and contract/assertion/overflow refutation; for CleverLang: exit `4` with `FAILED`; for `bee-lean`: exit `1` with `reject:`; for `doppio`: non-zero exit with `verdict 1`/`verdict 2`; for Rocq: non-zero exit with `Error:` proof failure).
- **Verification class transparency:** Dewdrop `--prove-only` (both native `.dew` and native `.lean`) runs an in-process interval/relational/inductive/ring/bitvec abstract engine + bounded model checker / W^X JIT + linear TCB proof-tape checker (`proof_check.dew`) with zero external SMT solver startup. Blood v0.0.26 has no static `ensures` theorem prover or SMT backend (`compiler/prove` is a BIR safety-check eliminator for bounds/overflow/div/shift, and `pkg/verify`'s `verify.property` returns `Proof.Sampled` rather than a proof); under `blood --db <empty-dir> check`, Blood genuinely and exhaustively verifies **9/18** exact-equivalent cases (`02`, `07`, `08`, `09`, `10`, `12`, `15`, `16`, `18`) at compile time via `pub const` evaluation + `requires`/`ensures` contract and checked-arithmetic checking (including 100,100-state `02_checked_div_safety` and 1,002,001-state `12_ring_poly_identity`), while leaving the remaining 9 unbounded universal/loop/termination cases (`01`, `03`–`06`, `11`, `13`, `14`, `17`) unverified (`—`, rather than weakening them to random sampling or hardcoded counterexamples; note that `blood profile --prove` separately proves `Index`/`int_add` safety on `04`/`05` and flags `int_add` unproved on `17`, and `blood test --engine vm` with `std.Tape` finds shrunk counterexamples on `17`, without proving `ensures` or loop termination). CleverLang `clever prove` runs its built-in bit-vector (CaDiCaL + LRAT) and data/invariant kernels without starting Lean, and drops into its audited Lean 4 backend (`proof by lean:`) on nonlinear arithmetic (`06_gcd_termination`, `12_ring_poly_identity`). SMT/ITP verifiers (Dafny, Verus, Lean 4, `slean`, Rocq, Frama-C/WP) support broader unbounded/higher-order theories at the cost of solver/kernel startup and search time; `bee-lean` and `doppio` measure standalone Lean 4 kernel re-checking of pre-exported `.ndjson` proof terms (excluding Lean elaboration/tactic search); bounded model checkers (Kani, CBMC) unwind loops up to a fixed bound.
