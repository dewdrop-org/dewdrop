# Dewdrop Formal Verification Benchmarks

Measured on `x86_64` (linux-x86_64), `7` runs after `1` warmup (cold CLI process invocation, prove-only mode with zero codegen where supported).

## Toolchains

| Verifier | Status | Version |
| --- | --- | --- |
| Dewdrop (`--prove-only`) | measured | `dewdrop 0.8.0 (self-hosted)` |
| Dewdrop (`dew prove`) | measured | `dewdrop 0.8.0 (self-hosted)` |
| Dewdrop (Lean 4) | measured | `dewdrop 0.8.0 (self-hosted)` |
| Blood (`blood check`) | measured | `blood 0.0.30 (#b47e811c, store vintage #0a10e4f8)` |
| CleverLang (`clever prove`) | measured | `clever 0.5.0 (native)` |
| Dafny | not installed | `—` |
| Verus (Rust) | not installed | `—` |
| Kani (Rust) | not installed | `—` |
| Lean 4 | measured | `Lean (version 4.37.1, x86_64-unknown-linux-gnu, commit 6be762c4573d467cf3159beda61a8e74cc269a36, Release)` |
| Leaner (Lean 4) | not installed | `—` |
| Leap (Lean 4) | not installed | `—` |
| slean (Lean 4) | measured | `slean 1.12.0 (Lean 4.37.0)` |
| Leap Kernel (Lean 4) | not installed | `—` |
| bee-lean (Lean 4) | measured | `bee-lean 1.1.0 (7dba70b)` |
| Doppio (Lean 4) | not installed | `—` |
| Rocq | measured | `The Rocq Prover, version 9.3.0` |
| CBMC (C) | not installed | `—` |
| Frama-C / WP (C) | not installed | `—` |

## Verification Latency (median ms) & Peak RSS (MiB)

| Benchmark | Class | Dewdrop (`--prove-only`) | Dewdrop (`dew prove`) | Dewdrop (Lean 4) | Blood (`blood check`) | CleverLang (`clever prove`) | Lean 4 | slean (Lean 4) | bee-lean (Lean 4) | Rocq |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `01_clamp_bounds` | contract | **1.73 ms** (4.19 MiB) | **2.33 ms** (4.19 MiB) | **1.92 ms** (5.71 MiB) | — | **27.06 ms** (114.55 MiB) | **138.76 ms** (328.07 MiB) | **198.09 ms** (657.78 MiB) | **116.55 ms** (153.23 MiB) | **65.81 ms** (72.94 MiB) |
| `02_checked_div_safety` | contract | **1.49 ms** (4.19 MiB) | **2.21 ms** (4.19 MiB) | **1.69 ms** (5.21 MiB) | **71.86 ms** (66.33 MiB) | **26.03 ms** (114.11 MiB) | **131.62 ms** (325.41 MiB) | **198.26 ms** (658.54 MiB) | **115.39 ms** (154.07 MiB) | **84.04 ms** (106.54 MiB) |
| `03_minmax_relational` | contract | **1.41 ms** (4.19 MiB) | **2.22 ms** (4.19 MiB) | **2.13 ms** (5.89 MiB) | — | **23.82 ms** (114.34 MiB) | **136.52 ms** (331.53 MiB) | **204.65 ms** (659.31 MiB) | **114.80 ms** (152.46 MiB) | **65.21 ms** (74.51 MiB) |
| `04_array_sum_loop` | loop | **1.56 ms** (4.31 MiB) | **2.21 ms** (4.31 MiB) | **1.64 ms** (5.06 MiB) | — | **63.54 ms** (114.67 MiB) | **155.65 ms** (332.41 MiB) | **224.78 ms** (660.20 MiB) | **127.59 ms** (159.78 MiB) | **77.17 ms** (88.54 MiB) |
| `05_find_first_loop` | loop | **1.60 ms** (4.31 MiB) | **2.20 ms** (4.31 MiB) | **1.88 ms** (5.08 MiB) | — | **67.22 ms** (115.71 MiB) | **156.52 ms** (334.94 MiB) | **224.29 ms** (660.52 MiB) | **134.93 ms** (174.27 MiB) | **75.19 ms** (89.16 MiB) |
| `06_gcd_termination` | loop | **1.46 ms** (4.19 MiB) | **2.17 ms** (4.19 MiB) | **1.57 ms** (5.08 MiB) | — | **2624.73 ms** (3401.36 MiB) | **119.70 ms** (326.66 MiB) | **206.97 ms** (659.00 MiB) | **34.06 ms** (44.46 MiB) | **71.81 ms** (79.96 MiB) |
| `07_bmc_ascii_disjoint` | bmc | **1.75 ms** (4.33 MiB) | **2.48 ms** (4.33 MiB) | **17.59 ms** (6.16 MiB) | **16.78 ms** (66.53 MiB) | **25.73 ms** (114.31 MiB) | **134.47 ms** (328.27 MiB) | **200.78 ms** (660.02 MiB) | **58.60 ms** (90.19 MiB) | **55.12 ms** (59.51 MiB) |
| `08_bmc_bitmask_cover` | bmc | **5.28 ms** (4.21 MiB) | **5.98 ms** (4.33 MiB) | **19.12 ms** (6.02 MiB) | **19.34 ms** (66.47 MiB) | **33.02 ms** (116.77 MiB) | **1592.12 ms** (603.91 MiB) | **881.68 ms** (938.16 MiB) | **284.83 ms** (253.37 MiB) | **56.78 ms** (59.78 MiB) |
| `09_concrete_fib_proof` | concrete | **1.74 ms** (4.56 MiB) | **2.59 ms** (4.56 MiB) | **17.56 ms** (6.50 MiB) | **18.27 ms** (66.36 MiB) | **62.31 ms** (115.81 MiB) | **118.26 ms** (325.12 MiB) | **192.72 ms** (660.31 MiB) | **35.97 ms** (55.40 MiB) | **57.17 ms** (61.36 MiB) |
| `10_neg_bad_postcondition` | negative | **1.76 ms** (7.31 MiB) | **2.81 ms** (7.31 MiB) | **1.75 ms** (5.44 MiB) | **17.74 ms** (67.84 MiB) | **29.18 ms** (116.36 MiB) | **103.80 ms** (321.54 MiB) | **189.65 ms** (660.90 MiB) | **122.81 ms** (160.39 MiB) | **61.57 ms** (71.97 MiB) |
| `11_abs_diff_bounds` | contract | **1.59 ms** (4.56 MiB) | **2.27 ms** (4.56 MiB) | **3.73 ms** (5.71 MiB) | — | **25.06 ms** (114.78 MiB) | **151.59 ms** (329.92 MiB) | **213.57 ms** (659.39 MiB) | **127.48 ms** (163.09 MiB) | **79.99 ms** (93.65 MiB) |
| `12_ring_poly_identity` | algebra | **1.53 ms** (4.44 MiB) | **2.63 ms** (4.44 MiB) | **1.80 ms** (5.69 MiB) | **181.63 ms** (66.13 MiB) | **2696.84 ms** (3402.68 MiB) | **127.45 ms** (323.89 MiB) | **199.35 ms** (659.58 MiB) | **109.92 ms** (147.50 MiB) | **72.02 ms** (84.34 MiB) |
| `13_bv_xor_swap` | bitvec | **1.31 ms** (4.06 MiB) | **1.70 ms** (4.06 MiB) | **1.88 ms** (5.81 MiB) | — | **24.02 ms** (113.82 MiB) | **105.03 ms** (321.77 MiB) | **191.66 ms** (660.18 MiB) | **154.96 ms** (189.45 MiB) | **82.54 ms** (96.35 MiB) |
| `14_binary_search_bounds` | loop | **1.82 ms** (4.31 MiB) | **2.23 ms** (4.31 MiB) | **2.03 ms** (5.21 MiB) | — | **121.05 ms** (117.78 MiB) | **230.63 ms** (341.64 MiB) | **280.44 ms** (659.12 MiB) | **147.89 ms** (184.05 MiB) | **129.78 ms** (156.41 MiB) |
| `15_bmc_popcount_bound` | bmc | **2.09 ms** (4.46 MiB) | **2.42 ms** (4.46 MiB) | **18.71 ms** (5.99 MiB) | **19.13 ms** (66.60 MiB) | **40.43 ms** (117.14 MiB) | **372.00 ms** (388.15 MiB) | **326.73 ms** (704.20 MiB) | **169.81 ms** (211.24 MiB) | **54.91 ms** (61.53 MiB) |
| `16_concrete_gcd_lcm` | concrete | **1.77 ms** (4.69 MiB) | **2.40 ms** (4.69 MiB) | **19.86 ms** (6.70 MiB) | **17.39 ms** (66.51 MiB) | **25.63 ms** (115.46 MiB) | **129.28 ms** (325.70 MiB) | **199.48 ms** (660.04 MiB) | **27.94 ms** (44.05 MiB) | **57.41 ms** (62.49 MiB) |
| `17_neg_overflow_midpoint` | negative | **1.88 ms** (7.31 MiB) | **2.56 ms** (7.31 MiB) | **1.86 ms** (5.69 MiB) | — | **44.70 ms** (120.53 MiB) | **106.01 ms** (321.60 MiB) | **190.51 ms** (660.39 MiB) | **130.12 ms** (165.89 MiB) | **55.44 ms** (63.20 MiB) |
| `18_neg_oob_index` | negative | **1.58 ms** (4.19 MiB) | **1.96 ms** (4.19 MiB) | **1.79 ms** (5.56 MiB) | **17.61 ms** (67.70 MiB) | **25.52 ms** (113.60 MiB) | **108.24 ms** (321.65 MiB) | **191.60 ms** (658.57 MiB) | **128.14 ms** (161.32 MiB) | **76.82 ms** (99.62 MiB) |
| `19_leap_borrow` | contract | **1.69 ms** (4.56 MiB) | **2.45 ms** (4.56 MiB) | — | — | — | **138.20 ms** (325.29 MiB) | **209.31 ms** (660.58 MiB) | **125.30 ms** (163.62 MiB) | — |
| `20_leap_enumeration` | concrete | **1.80 ms** (4.69 MiB) | **2.57 ms** (4.69 MiB) | — | — | — | **136.46 ms** (330.79 MiB) | **212.32 ms** (661.77 MiB) | **150.84 ms** (205.21 MiB) | — |
| `21_leap_trace` | concrete | **1.58 ms** (4.56 MiB) | **2.59 ms** (4.56 MiB) | — | — | — | **138.06 ms** (325.89 MiB) | **199.38 ms** (661.33 MiB) | **31.57 ms** (49.91 MiB) | — |
| `22_leap_probe` | kernel | — | — | — | — | — | **245.35 ms** (370.62 MiB) | **279.36 ms** (662.14 MiB) | **26.23 ms** (41.74 MiB) | — |
| `23_leap_tail` | kernel | — | — | — | — | — | **238.71 ms** (363.79 MiB) | **381.50 ms** (662.35 MiB) | **13.13 ms** (23.43 MiB) | — |
| `24_leap_probe_depth` | kernel | **1.36 ms** (4.19 MiB) | **2.15 ms** (4.19 MiB) | — | — | — | **261.23 ms** (346.11 MiB) | **230.78 ms** (660.15 MiB) | **18.18 ms** (28.60 MiB) | — |
| `25_leap_same_head` | kernel | — | — | — | — | — | **134.10 ms** (326.51 MiB) | **199.99 ms** (662.24 MiB) | **10754.78 ms** (1928.01 MiB) | — |
| `26_leap_same_head_body` | kernel | — | — | — | — | — | **143.44 ms** (330.31 MiB) | **208.27 ms** (662.53 MiB) | **10968.01 ms** (1935.82 MiB) | — |
| `27_leap_same_head_stuck` | kernel | — | — | — | — | — | **138.41 ms** (326.11 MiB) | **197.63 ms** (662.68 MiB) | **10811.99 ms** (1945.91 MiB) | — |
| `28_leaner_list_reverse` | inductive | — | — | — | — | — | **103.06 ms** (323.00 MiB) | **193.79 ms** (659.80 MiB) | **12.57 ms** (22.43 MiB) | — |
| `29_leaner_nat_parity` | algebra | **1.54 ms** (4.56 MiB) | **2.42 ms** (4.56 MiB) | — | — | — | **139.12 ms** (325.46 MiB) | **207.48 ms** (662.19 MiB) | **124.81 ms** (163.51 MiB) | — |
| `30_leaner_mod_linear` | contract | **1.76 ms** (4.69 MiB) | **2.60 ms** (4.69 MiB) | — | — | — | **156.67 ms** (327.07 MiB) | **206.12 ms** (661.67 MiB) | **127.35 ms** (168.24 MiB) | — |
| `31_leaner_aux_chain` | kernel | — | — | — | — | — | **134.25 ms** (320.86 MiB) | **195.87 ms** (662.24 MiB) | **4.06 ms** (9.61 MiB) | — |
| `32_leaner_classical_em` | kernel | — | — | **6.30 ms** (5.44 MiB) | — | — | **119.70 ms** (317.96 MiB) | **187.24 ms** (663.93 MiB) | **17.11 ms** (28.48 MiB) | — |
| `33_leaner_wide_inductive` | kernel | — | — | — | — | — | **178.32 ms** (328.43 MiB) | **226.92 ms** (661.34 MiB) | **12.73 ms** (23.66 MiB) | — |
| `34_leaner_reduction_rules` | kernel | — | — | — | — | — | **125.66 ms** (324.75 MiB) | **196.47 ms** (663.46 MiB) | **11.09 ms** (20.76 MiB) | — |

## Geometric-Mean Ratio vs Dewdrop (`--prove-only`)

| Verifier | Geo-mean time vs Dewdrop | Cases compared |
| --- | ---: | ---: |
| Dewdrop (`dew prove`) | 1.42x | 24/34 |
| Dewdrop (Lean 4) | 2.06x | 18/34 |
| Blood (`blood check`) | 14.04x | 9/34 |
| CleverLang (`clever prove`) | 33.50x | 18/34 |
| Lean 4 | 92.93x | 24/34 |
| slean (Lean 4) | 130.61x | 24/34 |
| bee-lean (Lean 4) | 55.36x | 24/34 |
| Rocq | 39.60x | 18/34 |

## Scale Benchmark: Full `self_host/` Compiler (143 files, 0 `assume`s)

- `dewdrop-dew --prove-only --prove-strict` (143 files, zero emitted bytes): **10331.27 ms** median (min 10309.72 ms, max 10346.15 ms), peak RSS **52.80 MiB**
