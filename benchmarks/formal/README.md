# Dewdrop Formal Verification Benchmarks

Cross-language benchmark suite comparing Dewdrop's first-class prove-only verifier (`dewdrop-dew --prove-only` and `dew prove`) against leading formal verification toolchains on **10 exact-equivalent benchmarks** spanning 5 verification classes:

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

## Included Language Equivalents

| Directory | Verifier | Invocation (prove-only / verify-only) |
| --- | --- | --- |
| `dew/` | Dewdrop (`--prove-only` & `dew prove`) | `build/dewdrop-dew --prove-only <file.dew>` / `build/dew prove --no-auto-stdlib <file.dew>` |
| `clever/` | [CleverLang](https://github.com/cleverlang/cleverlang) (`clever prove`) | `clever prove <file.clvr> --cache <empty-dir> -o <tmp.proofs.json>` (native kernel + CaDiCaL LRAT / Lean 4 for nonlinear `%`) |
| `dafny/` | Dafny | `dafny verify --verification-time-limit 30 <file.dfy>` |
| `verus/` | Verus (Rust) | `verus <file.rs>` |
| `kani/` | Kani (Rust) | `kani <file.rs>` |
| `lean/` | Lean 4 | `lean <file.lean>` |
| `slean/` | [slean](https://github.com/vjeux/slean) (pure-Rust Lean 4 drop-in) | `slean <file.lean>` (runs `lean/` directly) |
| `bee_lean/` | [bee-lean](https://github.com/ma4ypic4y/bee-lean) (Lean 4 kernel export checker) | `bee-lean <build/benchmarks/formal/bee_lean/file.ndjson>` (auto-exported via `leanexport` from `lean/`) |
| `cbmc/` | CBMC (C) | `cbmc --bounds-check --div-by-zero-check [--unwind N --unwinding-assertions] <file.c>` |
| `frama_c/` | Frama-C / WP (C + ACSL) | `frama-c -wp -wp-rte -wp-prover alt-ergo,z3 <file.c>` |

## Running

```sh
# List all benchmarks and detected verifiers on this machine
python3 benchmarks/formal/run_formal_benchmarks.py --list

# Run all installed verifiers + full self_host --prove-only --prove-strict and write RESULTS.md
just bench-formal

# Compare specific installed verifiers (e.g., Dewdrop vs Dafny vs Verus vs Lean 4 vs slean vs bee-lean vs CBMC)
python3 benchmarks/formal/run_formal_benchmarks.py \
    --lang dew --lang dafny --lang verus --lang lean --lang slean --lang bee_lean --lang cbmc \
    --runs 7 --warmup 1 --include-self-host --report
```

## Methodology Notes

- **Cold prove-only latency:** Every run spawns a fresh verifier process with zero codegen where supported (`dewdrop-dew --prove-only`, `dew prove`, `clever prove`, `dafny verify`, `verus`, `kani`, `lean`, `slean`, `bee-lean`, `cbmc`, `frama-c -wp`).
- **Peak RSS:** Measured per process with `/usr/bin/time -f %M`.
- **Verdict enforcement:** Positive cases (`01`–`09`) must pass verification; negative case (`10_neg_bad_postcondition`) must fail verification (for Dewdrop: exit `4` with `[REFUTED]`; for CleverLang: exit `4` with `FAILED`; for `bee-lean`: exit `1` with `reject:`).
- **Verification class transparency:** Dewdrop `--prove-only` runs an in-process interval/relational/inductive abstract engine + bounded model checker / W^X JIT + linear TCB proof-tape checker (`proof_check.dew`) with zero external SMT solver startup. CleverLang `clever prove` runs its built-in bit-vector (CaDiCaL + LRAT) and data/invariant kernels on 9 of 10 cases without starting Lean, and drops into its audited Lean 4 backend (`proof by lean:`) on `06_gcd_termination` (nonlinear `%`). SMT/ITP verifiers (Dafny, Verus, Lean 4, `slean`, Frama-C/WP) support broader unbounded/higher-order theories at the cost of solver/kernel startup and search time; `bee-lean` measures standalone Lean 4 kernel re-checking of pre-exported `.ndjson` proof terms (excluding Lean elaboration/tactic search); bounded model checkers (Kani, CBMC) unwind loops up to a fixed bound.
