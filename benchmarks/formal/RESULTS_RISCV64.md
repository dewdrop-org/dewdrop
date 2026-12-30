# Dewdrop Formal Verification Benchmarks

Measured on `riscv64 (StarFive VisionFive 2 JH7110)` (linux-riscv64), `3` runs after `1` warmup (cold CLI process invocation, prove-only mode with zero codegen where supported).

## Toolchains

| Verifier | Status | Version |
| --- | --- | --- |
| Dewdrop (`--prove-only`) | measured | `dewdrop 0.8.0 (self-hosted)` |
| Dewdrop (`dew prove`) | measured | `dewdrop 0.8.0 (self-hosted)` |
| Dewdrop (Lean 4) | measured | `dewdrop 0.8.0 (self-hosted)` |
| Blood (`blood check`) | not installed | `—` |
| CleverLang (`clever prove`) | not installed | `—` |
| Dafny | not installed | `—` |
| Verus (Rust) | not installed | `—` |
| Kani (Rust) | not installed | `—` |
| Lean 4 | not installed | `—` |
| Leaner (Lean 4) | not installed | `—` |
| Leap (Lean 4) | not installed | `—` |
| slean (Lean 4) | not installed | `—` |
| Leap Kernel (Lean 4) | measured | `leap-kernel 0.1.0 (a44b537)` |
| bee-lean (Lean 4) | not installed | `—` |
| Doppio (Lean 4) | not installed | `—` |
| Rocq | not installed | `—` |
| CBMC (C) | not installed | `—` |
| Frama-C / WP (C) | not installed | `—` |

## Verification Latency (median ms) & Peak RSS (MiB)

| Benchmark | Class | Dewdrop (`--prove-only`) | Dewdrop (`dew prove`) | Dewdrop (Lean 4) | Leap Kernel (Lean 4) |
| --- | --- | ---: | ---: | ---: | ---: |
| `01_clamp_bounds` | contract | **3.78 ms** (4.50 MiB) | **6.25 ms** (4.50 MiB) | **8.22 ms** (5.77 MiB) | **578.18 ms** (29.31 MiB) |
| `02_checked_div_safety` | contract | **3.60 ms** (4.62 MiB) | **6.06 ms** (4.62 MiB) | **4.75 ms** (5.39 MiB) | **551.29 ms** (30.08 MiB) |
| `03_minmax_relational` | contract | **4.16 ms** (4.50 MiB) | **6.57 ms** (4.50 MiB) | **9.60 ms** (5.88 MiB) | **542.07 ms** (29.09 MiB) |
| `04_array_sum_loop` | loop | **4.25 ms** (4.62 MiB) | **6.61 ms** (4.62 MiB) | **4.81 ms** (5.27 MiB) | **579.09 ms** (33.82 MiB) |
| `05_find_first_loop` | loop | **4.66 ms** (4.75 MiB) | **7.11 ms** (4.75 MiB) | **6.31 ms** (5.14 MiB) | **627.45 ms** (38.84 MiB) |
| `06_gcd_termination` | loop | **3.52 ms** (4.25 MiB) | **5.83 ms** (4.25 MiB) | **3.47 ms** (5.14 MiB) | **94.77 ms** (10.48 MiB) |
| `07_bmc_ascii_disjoint` | bmc | **6.08 ms** (4.89 MiB) | **8.48 ms** (4.89 MiB) | **7.79 ms** (5.64 MiB) | **186.91 ms** (16.96 MiB) |
| `08_bmc_bitmask_cover` | bmc | **105.12 ms** (4.89 MiB) | **107.43 ms** (4.89 MiB) | **47.35 ms** (5.38 MiB) | **8065.57 ms** (230.38 MiB) |
| `09_concrete_fib_proof` | concrete | **6.40 ms** (5.25 MiB) | **8.80 ms** (5.25 MiB) | **7.53 ms** (6.00 MiB) | **114.36 ms** (12.97 MiB) |
| `10_neg_bad_postcondition` | negative | **5.52 ms** (8.00 MiB) | **7.87 ms** (8.00 MiB) | **4.58 ms** (5.75 MiB) | **546.10 ms** (34.10 MiB) |
| `11_abs_diff_bounds` | contract | **4.76 ms** (4.75 MiB) | **7.22 ms** (4.75 MiB) | **35.57 ms** (5.50 MiB) | **1059.96 ms** (33.36 MiB) |
| `12_ring_poly_identity` | algebra | **3.65 ms** (4.50 MiB) | **6.09 ms** (4.50 MiB) | **4.37 ms** (5.50 MiB) | **918.49 ms** (28.59 MiB) |
| `13_bv_xor_swap` | bitvec | **2.87 ms** (4.25 MiB) | **5.30 ms** (4.25 MiB) | **7.06 ms** (5.38 MiB) | **793.11 ms** (44.61 MiB) |
| `14_binary_search_bounds` | loop | **6.10 ms** (4.62 MiB) | **8.56 ms** (4.62 MiB) | **9.74 ms** (5.27 MiB) | **693.17 ms** (43.58 MiB) |
| `15_bmc_popcount_bound` | bmc | **16.15 ms** (5.02 MiB) | **18.68 ms** (5.02 MiB) | **17.09 ms** (5.39 MiB) | **1804.73 ms** (73.34 MiB) |
| `16_concrete_gcd_lcm` | concrete | **6.39 ms** (5.38 MiB) | **8.84 ms** (5.38 MiB) | **7.97 ms** (6.02 MiB) | **98.35 ms** (10.95 MiB) |
| `17_neg_overflow_midpoint` | negative | **5.88 ms** (8.12 MiB) | **8.30 ms** (8.12 MiB) | **5.38 ms** (5.88 MiB) | **605.11 ms** (34.83 MiB) |
| `18_neg_oob_index` | negative | **3.67 ms** (4.75 MiB) | **6.28 ms** (4.75 MiB) | **4.70 ms** (5.75 MiB) | **584.62 ms** (35.35 MiB) |
| `19_leap_borrow` | contract | **5.81 ms** (4.75 MiB) | **8.16 ms** (4.75 MiB) | — | **566.41 ms** (35.99 MiB) |
| `20_leap_enumeration` | concrete | **7.33 ms** (5.25 MiB) | **9.57 ms** (5.25 MiB) | — | **665.21 ms** (38.34 MiB) |
| `21_leap_trace` | concrete | **10.19 ms** (5.38 MiB) | **12.67 ms** (5.38 MiB) | — | **115.30 ms** (12.81 MiB) |
| `22_leap_probe` | kernel | — | — | — | **62.79 ms** (10.95 MiB) |
| `23_leap_tail` | kernel | — | — | — | **85.19 ms** (10.59 MiB) |
| `24_leap_probe_depth` | kernel | **3.35 ms** (4.25 MiB) | **5.79 ms** (4.25 MiB) | — | **30921.04 ms** (617.72 MiB) |
| `25_leap_same_head` | kernel | — | — | — | **766.31 ms** (32.74 MiB) |
| `26_leap_same_head_body` | kernel | — | — | — | **449.48 ms** (22.07 MiB) |
| `27_leap_same_head_stuck` | kernel | — | — | — | **837.00 ms** (32.84 MiB) |
| `28_leaner_list_reverse` | inductive | — | — | — | **116.45 ms** (8.11 MiB) |
| `29_leaner_nat_parity` | algebra | **22.59 ms** (4.88 MiB) | **34.59 ms** (4.88 MiB) | — | **601.17 ms** (35.58 MiB) |
| `30_leaner_mod_linear` | contract | **31.90 ms** (4.88 MiB) | **44.75 ms** (4.88 MiB) | — | **624.69 ms** (36.34 MiB) |
| `31_leaner_aux_chain` | kernel | — | — | — | **17.32 ms** (6.48 MiB) |
| `32_leaner_classical_em` | kernel | — | — | **385.86 ms** (4.88 MiB) | **42.03 ms** (8.36 MiB) |
| `33_leaner_wide_inductive` | kernel | — | — | — | **69.48 ms** (8.11 MiB) |
| `34_leaner_reduction_rules` | kernel | — | — | — | **36.93 ms** (8.50 MiB) |

## Geometric-Mean Ratio vs Dewdrop (`--prove-only`)

| Verifier | Geo-mean time vs Dewdrop | Cases compared |
| --- | ---: | ---: |
| Dewdrop (`dew prove`) | 1.47x | 24/34 |
| Dewdrop (Lean 4) | 1.37x | 18/34 |
| Leap Kernel (Lean 4) | 92.40x | 24/34 |
