# Dewdrop Formal Verification Benchmarks

Measured on `arm64` (darwin-arm64), `5` runs after `1` warmup (cold CLI process invocation, prove-only mode with zero codegen where supported).

## Toolchains

| Verifier | Status | Version |
| --- | --- | --- |
| Dewdrop (`--prove-only`) | measured | `dewdrop 0.8.0 (self-hosted)` |
| Dewdrop (`dew prove`) | measured | `dewdrop 0.8.0 (self-hosted)` |
| Dewdrop (Lean 4) | measured | `dewdrop 0.8.0 (self-hosted)` |
| Blood (`blood check`) | measured | `blood 0.0.26 (#26b18274, store vintage #33f2e756)` |
| CleverLang (`clever prove`) | not installed | `—` |
| Dafny | not installed | `—` |
| Verus (Rust) | not installed | `—` |
| Kani (Rust) | not installed | `—` |
| Lean 4 | measured | `Lean (version 4.37.1, arm64-apple-darwin24.6.0, commit 6be762c4573d467cf3159beda61a8e74cc269a36, Release)` |
| Leaner (Lean 4) | measured | `Leaner 0.7.0 (Lean 4.35.0)` |
| Leap (Lean 4) | not installed | `—` |
| slean (Lean 4) | not installed | `—` |
| Leap Kernel (Lean 4) | measured | `leap-kernel 0.1.0 (a44b537)` |
| bee-lean (Lean 4) | not installed | `—` |
| Doppio (Lean 4) | not installed | `—` |
| Rocq | not installed | `—` |
| CBMC (C) | not installed | `—` |
| Frama-C / WP (C) | not installed | `—` |

## Verification Latency (median ms) & Peak RSS (MiB)

| Benchmark | Class | Dewdrop (`--prove-only`) | Dewdrop (`dew prove`) | Dewdrop (Lean 4) | Blood (`blood check`) | Lean 4 | Leaner (Lean 4) | Leap Kernel (Lean 4) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `01_clamp_bounds` | contract | **4.51 ms** (4.20 MiB) | **6.94 ms** (4.20 MiB) | **4.81 ms** (4.94 MiB) | — | **207.96 ms** (240.08 MiB) | **243.46 ms** (386.89 MiB) | **37.17 ms** (38.33 MiB) |
| `02_checked_div_safety` | contract | **4.43 ms** (4.14 MiB) | **6.88 ms** (4.14 MiB) | **4.51 ms** (4.58 MiB) | **106.32 ms** (46.94 MiB) | **201.94 ms** (239.45 MiB) | **236.90 ms** (384.02 MiB) | **37.26 ms** (37.64 MiB) |
| `03_minmax_relational` | contract | **4.49 ms** (4.16 MiB) | **6.91 ms** (4.16 MiB) | **5.00 ms** (5.38 MiB) | — | **209.23 ms** (241.34 MiB) | **243.80 ms** (387.48 MiB) | **35.37 ms** (39.25 MiB) |
| `04_array_sum_loop` | loop | **4.48 ms** (4.42 MiB) | **6.95 ms** (4.42 MiB) | **4.59 ms** (4.62 MiB) | — | **222.90 ms** (246.88 MiB) | **259.24 ms** (391.45 MiB) | **35.57 ms** (42.45 MiB) |
| `05_find_first_loop` | loop | **4.58 ms** (4.52 MiB) | **7.00 ms** (4.52 MiB) | **4.69 ms** (4.53 MiB) | — | **224.76 ms** (247.73 MiB) | **258.58 ms** (389.44 MiB) | **42.27 ms** (47.28 MiB) |
| `06_gcd_termination` | loop | **4.36 ms** (4.05 MiB) | **6.85 ms** (4.05 MiB) | **4.41 ms** (4.23 MiB) | — | **207.97 ms** (241.70 MiB) | **244.21 ms** (388.19 MiB) | **10.64 ms** (17.94 MiB) |
| `07_bmc_ascii_disjoint` | bmc | **4.67 ms** (4.52 MiB) | **7.06 ms** (4.52 MiB) | **4.79 ms** (4.69 MiB) | **67.44 ms** (47.62 MiB) | **206.03 ms** (239.53 MiB) | **239.68 ms** (383.14 MiB) | **16.61 ms** (24.50 MiB) |
| `08_bmc_bitmask_cover` | bmc | **12.25 ms** (4.55 MiB) | **14.64 ms** (4.55 MiB) | **7.87 ms** (4.56 MiB) | **70.01 ms** (46.94 MiB) | **1598.52 ms** (515.64 MiB) | **923.48 ms** (601.97 MiB) | **673.17 ms** (296.83 MiB) |
| `09_concrete_fib_proof` | concrete | **4.63 ms** (4.73 MiB) | **7.14 ms** (4.73 MiB) | **4.75 ms** (5.20 MiB) | **67.87 ms** (46.84 MiB) | **199.46 ms** (239.44 MiB) | **236.83 ms** (386.81 MiB) | **12.49 ms** (20.61 MiB) |
| `10_neg_bad_postcondition` | negative | **4.47 ms** (4.20 MiB) | **6.89 ms** (4.20 MiB) | **4.58 ms** (4.69 MiB) | **34.70 ms** (47.45 MiB) | **194.00 ms** (232.09 MiB) | **231.45 ms** (379.88 MiB) | **37.07 ms** (41.34 MiB) |
| `11_abs_diff_bounds` | contract | **4.55 ms** (4.52 MiB) | **7.01 ms** (4.52 MiB) | **6.91 ms** (4.81 MiB) | — | **221.24 ms** (241.38 MiB) | **254.84 ms** (388.11 MiB) | **38.77 ms** (45.52 MiB) |
| `12_ring_poly_identity` | algebra | **4.37 ms** (4.17 MiB) | **6.81 ms** (4.17 MiB) | **4.47 ms** (4.42 MiB) | **243.07 ms** (46.16 MiB) | **200.56 ms** (235.86 MiB) | **237.42 ms** (382.92 MiB) | **36.44 ms** (36.98 MiB) |
| `13_bv_xor_swap` | bitvec | **4.33 ms** (3.83 MiB) | **6.75 ms** (3.83 MiB) | **4.70 ms** (4.59 MiB) | — | **194.60 ms** (233.30 MiB) | **229.82 ms** (381.27 MiB) | **52.06 ms** (52.25 MiB) |
| `14_binary_search_bounds` | loop | **4.76 ms** (4.64 MiB) | **7.19 ms** (4.64 MiB) | **4.87 ms** (4.72 MiB) | — | **284.18 ms** (255.23 MiB) | **312.97 ms** (394.11 MiB) | **43.46 ms** (49.84 MiB) |
| `15_bmc_popcount_bound` | bmc | **5.33 ms** (4.64 MiB) | **7.77 ms** (4.64 MiB) | **5.47 ms** (4.69 MiB) | **67.28 ms** (47.08 MiB) | **425.52 ms** (302.92 MiB) | **348.43 ms** (420.34 MiB) | **112.46 ms** (84.50 MiB) |
| `16_concrete_gcd_lcm` | concrete | **4.72 ms** (4.84 MiB) | **7.15 ms** (4.84 MiB) | **4.79 ms** (5.16 MiB) | **67.15 ms** (47.55 MiB) | **202.03 ms** (240.30 MiB) | **233.67 ms** (387.53 MiB) | **11.06 ms** (18.34 MiB) |
| `17_neg_overflow_midpoint` | negative | **4.49 ms** (4.31 MiB) | **6.91 ms** (4.31 MiB) | **4.57 ms** (4.72 MiB) | — | **194.29 ms** (232.27 MiB) | **225.40 ms** (380.02 MiB) | **37.88 ms** (41.12 MiB) |
| `18_neg_oob_index` | negative | **4.42 ms** (4.25 MiB) | **6.89 ms** (4.25 MiB) | **4.57 ms** (4.69 MiB) | **34.28 ms** (47.52 MiB) | **193.71 ms** (232.11 MiB) | **226.16 ms** (379.94 MiB) | **37.61 ms** (42.23 MiB) |
| `19_leap_borrow` | contract | **4.60 ms** (4.52 MiB) | **7.11 ms** (4.52 MiB) | — | — | **207.02 ms** (236.58 MiB) | **237.26 ms** (383.08 MiB) | **36.11 ms** (45.02 MiB) |
| `20_leap_enumeration` | concrete | **4.78 ms** (4.80 MiB) | **7.20 ms** (4.80 MiB) | — | — | **204.65 ms** (242.83 MiB) | **236.33 ms** (391.27 MiB) | **40.97 ms** (44.81 MiB) |
| `21_leap_trace` | concrete | **4.97 ms** (4.78 MiB) | **7.40 ms** (4.78 MiB) | — | — | **203.74 ms** (240.83 MiB) | **236.36 ms** (389.53 MiB) | **12.13 ms** (20.48 MiB) |
| `22_leap_probe` | kernel | — | — | — | — | **291.77 ms** (281.97 MiB) | **361.12 ms** (425.38 MiB) | **8.29 ms** (16.83 MiB) |
| `23_leap_tail` | kernel | — | — | — | — | **289.50 ms** (275.95 MiB) | **345.24 ms** (422.62 MiB) | **10.16 ms** (17.89 MiB) |
| `24_leap_probe_depth` | kernel | **4.40 ms** (3.94 MiB) | **6.78 ms** (3.94 MiB) | — | — | **307.14 ms** (259.17 MiB) | **332.84 ms** (406.45 MiB) | **2676.60 ms** (795.42 MiB) |
| `25_leap_same_head` | kernel | — | — | — | — | **204.40 ms** (237.70 MiB) | **235.80 ms** (387.53 MiB) | **37.50 ms** (38.03 MiB) |
| `26_leap_same_head_body` | kernel | — | — | — | — | **211.49 ms** (243.47 MiB) | **241.90 ms** (393.14 MiB) | **24.68 ms** (25.88 MiB) |
| `27_leap_same_head_stuck` | kernel | — | — | — | — | **204.45 ms** (237.64 MiB) | **235.09 ms** (387.42 MiB) | **40.75 ms** (36.30 MiB) |
| `28_leaner_list_reverse` | inductive | — | — | — | — | **193.64 ms** (233.28 MiB) | **224.80 ms** (378.12 MiB) | **6.98 ms** (14.02 MiB) |
| `29_leaner_nat_parity` | algebra | **4.53 ms** (4.48 MiB) | **7.03 ms** (4.48 MiB) | — | — | **208.12 ms** (237.09 MiB) | **236.60 ms** (383.44 MiB) | **38.16 ms** (44.50 MiB) |
| `30_leaner_mod_linear` | contract | **4.76 ms** (4.67 MiB) | **7.15 ms** (4.67 MiB) | — | — | **213.51 ms** (237.58 MiB) | **240.63 ms** (381.00 MiB) | **39.40 ms** (44.80 MiB) |
| `31_leaner_aux_chain` | kernel | — | — | — | — | **196.03 ms** (232.66 MiB) | **229.65 ms** (380.91 MiB) | **5.42 ms** (8.73 MiB) |
| `32_leaner_classical_em` | kernel | — | — | **9.21 ms** (4.28 MiB) | — | **191.49 ms** (229.02 MiB) | **222.89 ms** (374.75 MiB) | **7.51 ms** (14.80 MiB) |
| `33_leaner_wide_inductive` | kernel | — | — | — | — | **231.14 ms** (243.53 MiB) | **260.11 ms** (390.47 MiB) | **8.47 ms** (10.56 MiB) |
| `34_leaner_reduction_rules` | kernel | — | — | — | — | **198.79 ms** (235.69 MiB) | **231.69 ms** (380.91 MiB) | **7.24 ms** (14.23 MiB) |

## Geometric-Mean Ratio vs Dewdrop (`--prove-only`)

| Verifier | Geo-mean time vs Dewdrop | Cases compared |
| --- | ---: | ---: |
| Dewdrop (`dew prove`) | 1.52x | 24/34 |
| Dewdrop (Lean 4) | 1.03x | 18/34 |
| Blood (`blood check`) | 13.74x | 9/34 |
| Lean 4 | 49.80x | 24/34 |
| Leaner (Lean 4) | 55.16x | 24/34 |
| Leap Kernel (Lean 4) | 9.01x | 24/34 |

## Scale Benchmark: Full `self_host/` Compiler (140 files, 0 `assume`s)

- `dewdrop-dew --prove-only --prove-strict` (140 files, zero emitted bytes): **9180.15 ms** median (min 9093.38 ms, max 9254.51 ms), peak RSS **67.92 MiB**
