# Large-Scale Lean 4 Corpus & Fermat Benchmarks: Dewdrop vs `slean 1.29.0` vs Lean 4

Same-machine measurements covering:
1. **Sorry-free Fermat's Last Theorem (`n = 4`)** (`benchmarks/formal/lean/35_fermat_n4.lean`) verified head-to-head across **Dewdrop**, **`slean 1.29.0`**, and **upstream Lean 4.36.0**;
2. **Full-project Lake builds** from the [slean 1.29.0](https://github.com/vjeux/slean) release (`ImperialCollegeLondon/FLT` 261 modules, `AxiomMath/lean-openssl` 235 modules, and `vjeux/lean-bench` core suite);
3. **Pure-Dew native `.olean` v2 binary decoding & strict axiom auditing** (`dew lake olean --prove-strict` / `dew lean --prove-strict <file.olean>`);
4. **Dewdrop compiler improvements landed** (`module`/`public` Lean 4.35/4.36 support, Lake discovery, recursive WHNF stack reuse in `cic_whnf.dew`, and single-pass SSA loop-preheader array hoisting in `mem2reg.dew`).

**Verdict:** On sorry-free Fermat's Last Theorem (`n = 4`, `35_fermat_n4.lean`), Dewdrop proves the file in **4.76 ms (`6.31 MiB` RSS)** direct / **14.82 ms (`7.00 MiB`)** via `dew lean` — **50.5× faster than `slean 1.29.0` (240.53 ms, 299.47 MiB)** and **55.8× faster than `Lean 4.36.0` (265.63 ms, 506.71 MiB)**. On the full 261-module `ImperialCollegeLondon/FLT` Lake build, `slean 1.29.0` takes **1m 33.9s (93.9s)** vs Lean 4.36.0 **2m 42.0s (162.0s)** (**1.72× faster**), while Dewdrop's pure-Dew `.olean` auditor decodes and strictly audits all 261 `FLT` modules (`3,809,809` `Expr` nodes) in **312.14 ms (`13.40 MiB` RSS)** and pinpoints all 25 `sorryAx` and 3 custom axioms.

## Environment

- **CPU**: `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics` (`16` logical CPUs)
- **Dewdrop**: Self-hosted `build/dew` + `build/dewdrop-dew` (with `cic_whnf.dew` stack reuse + `mem2reg.dew` loop-preheader array hoisting)
- **slean**: `v4.35.0-slean.1.29.0` & `v4.36.0-slean.1.29.0` (SHA-256 verified official Linux x86-64 releases)
- **Lean 4**: upstream `v4.35.0` & `v4.36.0` (official Linux x86-64 releases)
- **Timer & RSS**: `scripts/measure_process.c` (`CLOCK_MONOTONIC` wall time + `wait4` peak RSS)

## Head-to-Head: Sorry-Free Fermat's Last Theorem (`n = 4`) — `benchmarks/formal/lean/35_fermat_n4.lean`

Zero `sorry`, zero `axiom`, zero `assume`, zero Mathlib dependencies: 7 unbounded all-`Nat` descent/algebraic theorems plus a 4-step Newton self-certifying kernel proof (`r^2 < x^4 + y^4 < (r + 1)^2`) certifying `x^4 + y^4 ≠ z^2` and `x^4 + y^4 ≠ z^4` for all `1 ≤ x ≤ y ≤ 20` (210 quartic pairs). Measured over 5 runs (median):

| Engine | Median Wall | Peak RSS | Speedup vs `slean` | Speedup vs Lean 4 | Exit |
| --- | ---: | ---: | ---: | ---: | ---: |
| **Dewdrop (`dewdrop-dew --prove-only --prove-strict`)** | **4.76 ms** | **6.31 MiB** | **50.5× faster** | **55.8× faster** | `0` |
| **Dewdrop (`dew lean --prove-strict --check`)** | **14.82 ms** | **7.00 MiB** | **16.2× faster** | **17.9× faster** | `0` |
| `slean 1.29.0` (`v4.36.0`) | 240.53 ms | 299.47 MiB | 1.00× | 1.10× | `0` |
| Upstream `Lean 4.36.0` | 265.63 ms | 506.71 MiB | 0.91× | 1.00× | `0` |

## Pure-Dew Upstream `.olean` v2 Binary Reader & Strict Axiom Auditor (`dew lake olean` / `dew lean`)

Implemented in `tooling/common/lean_olean.dew` (verified under `just check-cli-prove`, `0 assumes`). Decodes Lean 4.35/4.36 multi-region `.olean` + `.olean.server` + `.olean.private` bundles, reconstructs `ModuleData`/`Name`/`ConstantInfo`, traverses `Expr` DAGs iteratively, detects `sorryAx` and non-standard custom axioms, and fails closed (`exit 4`) under `--prove-strict`. Measured over 3 runs (median):

| Target Corpus | Modules | Decoded Consts / `Expr` Nodes | Median Wall | Peak RSS | `sorryAx` / Custom Axioms | `--prove-strict` |
| --- | ---: | ---: | ---: | ---: | --- | ---: |
| **`ImperialCollegeLondon/FLT`** | 261 | 9,822 consts / 3,809,809 nodes | **312.14 ms** | **13.40 MiB** | `sorryAx=25`, `Odlyzko_statement`, `knownin1980s`, `Mazur_statement` | `exit 4` (fail-closed) |
| **`AxiomMath/lean-openssl/spec`** | 163 | 9,379 consts / 948,989 nodes | **113.32 ms** | **11.90 MiB** | `sorryAx=0`, `custom_axioms=0` (`[propext]`) | `exit 0` (clean) |
| **`35_fermat_n4.olean`** | 1 | 24 consts / 2,891 nodes | **1.00 ms** | **1.03 MiB** | `sorryAx=0`, `custom_axioms=0` | `exit 0` (clean) |

## Full-Project Lake Builds (`slean 1.29.0` vs Upstream Lean 4)

| Project | Lean Ver | Modules | `slean 1.29.0` Wall | Lean 4 Wall | Speedup | `slean` Peak RSS | Lean 4 Peak RSS |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **Fermat's Last Theorem** (`ImperialCollegeLondon/FLT` `c507a322`) | `v4.36.0` | 261 | 1m 33.9s (93.9s) | 2m 42.0s (162.0s) | **1.72×** | 9054.6 MiB | 6755.6 MiB |
| **OpenSSL Verification** (`AxiomMath/lean-openssl` `a539d749`) | `v4.35.0` | 235 | 1m 03.6s (63.6s) | 7m 05.4s (425.4s) | **6.68×** | 6921.0 MiB | 9114.6 MiB |

> **Note on `ImperialCollegeLondon/FLT`:** Prebuilt Mathlib4 (`fc4f59e5`) `.olean` files were restored via `lake exe cache get` before timing so both toolchains compile the exact 261 `FLT` modules from clean `.lake/build`. As independently confirmed by Dewdrop's `.olean` auditor above, `FLT` currently still contains `sorryAx=25` and 3 unproved custom axioms (`Odlyzko_statement`, `knownin1980s`, `Mazur_statement`).

## `vjeux/lean-bench` Core Single-File Benchmarks (`v4.36.0`)

| Benchmark | `slean 1.29.0` | Lean 4.36.0 | Speedup | `slean` RSS | Lean 4 RSS |
| --- | ---: | ---: | ---: | ---: | ---: |
| `bv-lrat` | 4.80s | 7.69s | 1.60× | 494.8 MiB | 953.6 MiB |
| `bv-sat` | 7.90s | 10.78s | 1.37× | 477.4 MiB | 897.8 MiB |
| `grind` | 6.87s | 20.01s | 2.91× | 650.5 MiB | 1595.1 MiB |
| `simp` | 4.46s | 13.28s | 2.98× | 657.2 MiB | 812.4 MiB |
| `doomed-tc-search` | 1.92s | 4.67s | 2.42× | 554.6 MiB | 783.8 MiB |
| `generated-data-heavy` | 14.62s | 18.09s | 1.24× | 1281.3 MiB | 1396.4 MiB |
| `parser-macro` | 8.21s | 16.85s | 2.05× | 850.9 MiB | 1205.5 MiB |
| `pretty-print` | 2.95s | 3.75s | 1.27× | 674.5 MiB | 1738.4 MiB |
| `recursion-match` | 12.60s | 18.43s | 1.46× | 1331.2 MiB | 2054.7 MiB |
| `structures` | 3.79s | 9.98s | 2.64× | 349.7 MiB | 548.8 MiB |
| `big-proof` | 2.25s | 29.55s | 13.14× | 2005.5 MiB | 2668.5 MiB |
| `kernel-reduce` | 2.48s | 19.48s | 7.84× | 571.5 MiB | 978.1 MiB |
| `codegen` | 6.96s | 12.98s | 1.87× | 574.1 MiB | 789.5 MiB |
| `interpreter` | 1.32s | 13.94s | 10.58× | 413.1 MiB | 1763.4 MiB |
| `import-lean` | 0.23s | 0.58s | 2.50× | 317.3 MiB | 1675.2 MiB |
| **Total / Geomean (15 cases)** | **81.36s** | **200.07s** | **2.46× total / 2.70× gm** | — | — |

## Direct Same-Machine Head-to-Head on Shared Small Lean 4 Proofs (3-run median)

| Shared Proof (`benchmarks/formal/lean/`) | `dew lean` CLI | `slean 1.29.0` (`v4.36.0`) | Lean `4.36.0` | `dew` vs `slean` | `dew` vs Lean 4 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `01_clamp_bounds.lean` | **13.60 ms** (`6.2 MiB`) | 218.71 ms (`244.2 MiB`) | 178.05 ms (`484.9 MiB`) | **16.1× faster** | **13.1× faster** |
| `08_bmc_bitmask_cover.lean` | **13.58 ms** (`6.4 MiB`) | 322.64 ms (`274.2 MiB`) | 2079.12 ms (`760.0 MiB`) | **23.8× faster** | **153.1× faster** |
| `14_binary_search_bounds.lean` | **13.77 ms** (`6.2 MiB`) | 297.62 ms (`283.9 MiB`) | 280.90 ms (`497.9 MiB`) | **21.6× faster** | **20.4× faster** |
| `32_leaner_classical_em.lean` | **14.37 ms** (`6.4 MiB`) | 146.37 ms (`194.6 MiB`) | 138.37 ms (`477.2 MiB`) | **10.2× faster** | **9.6× faster** |
| **`35_fermat_n4.lean` (5-run med)** | **14.82 ms** (`7.0 MiB`) / **4.76 ms** direct | 240.53 ms (`299.5 MiB`) | 265.63 ms (`506.7 MiB`) | **16.2× / 50.5× faster** | **17.9× / 55.8× faster** |

## Dewdrop Compiler Fixes Landed & Remaining Corpus Gaps

### Landed in This Branch (Verified via `self-host`, `check-layers`, `check-lean`, `check-compile-budget`, `check-self-host-prove`, `check-cli-prove`, `check-cross`)

1. **Lean 4.35/4.36 `module` / `public` / `meta` / `expose` + Fail-Closed Guard** (`self_host/10_frontend/lean_decl.dew`, `fixtures/lean/cp27_module_public.lean`): Recognizes Lean 4.35+ module headers and declaration modifiers, and fails closed (`DIAG_UNSUPPORTED_ON_TARGET`) on unrecognized top-level tokens instead of emitting 0 functions and exiting 0 vacuously.
2. **Lake Workspace Entry & Import Discovery** (`tooling/common/lean_resolve.dew`): Discovers `root`, `defaultTargets`, `globs` (stripping `.*`), `name`, and `Main`; scans `public import`, `meta import`, and `import all` (`FLT.lean` now resolves all 260 `FLT.*` imports).
3. **Native Pure-Dew `.olean` v2 Reader & Axiom Auditor** (`tooling/common/lean_olean.dew`, `tooling/cli/main.dew`): Reads multi-region `.olean` + `.olean.server` + `.olean.private` caches directly in pure Dew (`dew lean [--prove-strict] <file.olean>` and `dew lake olean [--prove-strict] [DIR]`).
4. **Recursive Proof Reduction Stack Reuse** (`self_host/20_midend/cic_whnf.dew`): Reuses a single caller-owned `work` stack (using `.truncate()` / `SVC_ARRAY_TRUNCATE`, natively supported in `proof_eval`) and fast-paths non-reducible `CIC_CONST` / `CIC_APP` heads before allocation.
5. **Single-Pass SSA Loop-Preheader Array Hoisting** (`self_host/20_midend/mem2reg.dew`): Hoists non-escaping loop-local `SVC_ARRAY_NEW` / `SVC_ARRAY_NEW_U8` allocations to each outermost valid loop preheader and replaces in-loop allocations with `SVC_ARRAY_TRUNCATE(h, 0, 1)`. Eliminated both `exit 70` scratch traps (`RecursionMatch.lean` now cleanly reaches `gcd'_dvd` `[UNDECIDED]` `exit 4` instead of trapping in `index`; `bisect_row4.lean` verifies `exit 0`; `FLT` `.olean` audit sped up 2.47× from 772 ms to 312 ms).

### Remaining Gaps for Full Mathlib / OpenSSL Source-Level Verification

| Compiler Layer | Remaining Gap |
| --- | --- |
| **Frontend / Syntax & Macros** (`self_host/10_frontend/lean_*.dew`) | Full Lean 4 macro/elaborator syntax (`macro`, `syntax`, `elab`, `deriving`, nested `section`/`namespace` scoping, `open` selective imports, `set_option`, `#guard_msgs`, `where` clauses, Unicode math notation). |
| **Elaborator & Typeclasses** (`self_host/20_midend/lean_cic_elab.dew`) | Deep Mathlib typeclass hierarchies (`Ring`, `Field`, `GaloisRepresentation`, `PrimeModulus`, `NeZero`), coercions, and implicit metavariable unification. |
| **Tactic Engine & Proof Automation** (`self_host/20_midend/proof_*.dew`) | Heavy Lean 4 tactics (`bv_decide` + LRAT certificates, `grind`, large `simp` databases, `aesop`, `linarith`) and full Mathlib `.olean` environment import into `CicArena`. |
