# Dewdrop Formal Verification Benchmarks

Measured on `x86_64` (linux-x86_64), `7` runs after `1` warmup (cold CLI process invocation, prove-only mode with zero codegen where supported).

## Toolchains

| Verifier | Status | Version |
| --- | --- | --- |
| Dewdrop (`--prove-only`) | measured | `dewdrop 0.7.0 (self-hosted)` |
| Dewdrop (`dew prove`) | measured | `dewdrop 0.7.0 (self-hosted)` |
| Dewdrop (Lean 4) | measured | `dewdrop 0.7.0 (self-hosted)` |
| Blood (`blood check`) | measured | `blood 0.0.26 (#9278c48e, store vintage #33f2e756)` |
| CleverLang (`clever prove`) | measured | `clever 0.4.2 (build cleverlang 356a17f5+dirty, cleverc e725e96, 2026-12-22, std sha256:c7bdb6858a293dea4dbb8ee20e30bd30110873a8e0b319bfce8592a119b0d56e)` |
| Dafny | measured | `4.11.0+fcb2042d6d043a2634f0854338c08feeaaaf4ae2` |
| Verus (Rust) | measured | `Verus 0.2026.12.20.7c69201` |
| Kani (Rust) | not installed | `—` |
| Lean 4 | measured | `Lean (version 4.37.1, x86_64-unknown-linux-gnu, commit 6be762c4573d467cf3159beda61a8e74cc269a36, Release)` |
| slean (Lean 4) | measured | `slean 1.12.0 (Lean 4.37.0)` |
| bee-lean (Lean 4) | measured | `bee-lean 1.1.0 (7dba70b)` |
| Doppio (Lean 4) | measured | `doppio release-20261224 (x86_64 verified asm)` |
| Rocq | measured | `The Rocq Prover, version 9.3.0` |
| CBMC (C) | measured | `6.11.0 (cbmc-6.11.0)` |
| Frama-C / WP (C) | not installed | `—` |

## Verification Latency (median ms) & Peak RSS (MiB)

| Benchmark | Class | Dewdrop (`--prove-only`) | Dewdrop (`dew prove`) | Dewdrop (Lean 4) | Blood (`blood check`) | CleverLang (`clever prove`) | Dafny | Verus (Rust) | Lean 4 | slean (Lean 4) | bee-lean (Lean 4) | Doppio (Lean 4) | Rocq | CBMC (C) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `01_clamp_bounds` | contract | **1.50 ms** (3.88 MiB) | **2.23 ms** (3.88 MiB) | **4.49 ms** (5.12 MiB) | — | **58.34 ms** (52.86 MiB) | **669.33 ms** (96.07 MiB) | **525.33 ms** (342.38 MiB) | **135.95 ms** (328.07 MiB) | **195.19 ms** (673.50 MiB) | **120.83 ms** (153.44 MiB) | **35.24 ms** (246.00 MiB) | **76.68 ms** (72.86 MiB) | **31.17 ms** (22.79 MiB) |
| `02_checked_div_safety` | contract | **1.30 ms** (3.88 MiB) | **2.10 ms** (3.88 MiB) | **4.28 ms** (4.88 MiB) | **70.83 ms** (64.50 MiB) | **122.58 ms** (81.14 MiB) | **648.14 ms** (95.22 MiB) | **546.79 ms** (343.33 MiB) | **130.59 ms** (325.46 MiB) | **192.44 ms** (671.59 MiB) | **128.46 ms** (154.44 MiB) | **35.06 ms** (242.02 MiB) | **93.06 ms** (106.76 MiB) | **34.62 ms** (22.77 MiB) |
| `03_minmax_relational` | contract | **1.78 ms** (4.12 MiB) | **2.56 ms** (4.00 MiB) | **5.22 ms** (5.38 MiB) | — | **61.15 ms** (59.16 MiB) | **665.34 ms** (95.64 MiB) | **535.87 ms** (342.38 MiB) | **143.97 ms** (331.60 MiB) | **196.31 ms** (671.96 MiB) | **117.78 ms** (152.55 MiB) | **35.59 ms** (244.02 MiB) | **75.53 ms** (74.55 MiB) | **54.82 ms** (22.72 MiB) |
| `04_array_sum_loop` | loop | **1.30 ms** (3.88 MiB) | **2.01 ms** (3.88 MiB) | **4.38 ms** (4.88 MiB) | — | **402.70 ms** (82.08 MiB) | **676.73 ms** (99.34 MiB) | **545.74 ms** (348.89 MiB) | **157.00 ms** (334.34 MiB) | **224.39 ms** (671.45 MiB) | **125.39 ms** (160.10 MiB) | **37.32 ms** (242.02 MiB) | **89.65 ms** (88.68 MiB) | **36.09 ms** (22.72 MiB) |
| `05_find_first_loop` | loop | **1.47 ms** (4.00 MiB) | **2.29 ms** (4.00 MiB) | **4.37 ms** (4.75 MiB) | — | **464.12 ms** (80.43 MiB) | **688.33 ms** (99.66 MiB) | **558.06 ms** (348.31 MiB) | **159.89 ms** (334.64 MiB) | **225.68 ms** (672.60 MiB) | **140.27 ms** (174.50 MiB) | **40.78 ms** (264.02 MiB) | **79.61 ms** (89.16 MiB) | **43.20 ms** (22.70 MiB) |
| `06_gcd_termination` | loop | **1.37 ms** (3.75 MiB) | **1.95 ms** (3.75 MiB) | **4.09 ms** (4.75 MiB) | — | **2155.82 ms** (2755.13 MiB) | **660.81 ms** (95.72 MiB) | **537.30 ms** (339.79 MiB) | **118.87 ms** (326.73 MiB) | **203.46 ms** (672.45 MiB) | **29.38 ms** (44.86 MiB) | **15.60 ms** (201.14 MiB) | **77.96 ms** (80.29 MiB) | **173.21 ms** (32.84 MiB) |
| `07_bmc_ascii_disjoint` | bmc | **1.91 ms** (4.12 MiB) | **2.62 ms** (4.12 MiB) | **4.88 ms** (5.12 MiB) | **18.10 ms** (64.97 MiB) | **35.44 ms** (45.53 MiB) | **657.24 ms** (95.46 MiB) | **531.18 ms** (341.20 MiB) | **141.02 ms** (328.14 MiB) | **193.73 ms** (673.58 MiB) | **59.75 ms** (90.27 MiB) | **15.94 ms** (221.14 MiB) | **60.30 ms** (59.52 MiB) | **30.27 ms** (22.77 MiB) |
| `08_bmc_bitmask_cover` | bmc | **21.26 ms** (4.12 MiB) | **22.05 ms** (4.12 MiB) | **14.18 ms** (4.88 MiB) | **20.11 ms** (64.96 MiB) | **38.21 ms** (45.74 MiB) | **697.56 ms** (99.68 MiB) | **559.14 ms** (341.14 MiB) | **1619.92 ms** (603.95 MiB) | **880.69 ms** (912.19 MiB) | **286.63 ms** (253.57 MiB) | **85.81 ms** (306.00 MiB) | **59.72 ms** (59.79 MiB) | **30.27 ms** (22.80 MiB) |
| `09_concrete_fib_proof` | concrete | **1.47 ms** (4.38 MiB) | **2.16 ms** (4.38 MiB) | **4.84 ms** (5.25 MiB) | **18.50 ms** (65.18 MiB) | **147.89 ms** (56.20 MiB) | **738.43 ms** (100.19 MiB) | **544.97 ms** (339.33 MiB) | **122.62 ms** (325.14 MiB) | **191.54 ms** (672.55 MiB) | **35.96 ms** (55.69 MiB) | **15.99 ms** (223.14 MiB) | **57.42 ms** (61.40 MiB) | **34.64 ms** (22.77 MiB) |
| `10_neg_bad_postcondition` | negative | **1.65 ms** (6.62 MiB) | **2.30 ms** (6.62 MiB) | **4.46 ms** (5.00 MiB) | **17.88 ms** (66.28 MiB) | **33.79 ms** (45.08 MiB) | **666.65 ms** (95.71 MiB) | **512.11 ms** (343.87 MiB) | **105.42 ms** (321.48 MiB) | **184.21 ms** (671.43 MiB) | **128.16 ms** (160.71 MiB) | **35.65 ms** (241.90 MiB) | **71.98 ms** (71.86 MiB) | **29.84 ms** (22.77 MiB) |
| `11_abs_diff_bounds` | contract | **1.49 ms** (4.12 MiB) | **2.37 ms** (4.12 MiB) | **6.16 ms** (4.88 MiB) | — | **45.60 ms** (57.59 MiB) | **692.46 ms** (100.42 MiB) | **531.23 ms** (340.14 MiB) | **152.67 ms** (329.88 MiB) | **201.96 ms** (671.72 MiB) | **120.89 ms** (163.38 MiB) | **38.12 ms** (308.02 MiB) | **100.98 ms** (93.73 MiB) | **63.83 ms** (22.70 MiB) |
| `12_ring_poly_identity` | algebra | **1.40 ms** (3.88 MiB) | **2.23 ms** (3.88 MiB) | **4.57 ms** (4.88 MiB) | **189.15 ms** (64.93 MiB) | **2255.21 ms** (2755.00 MiB) | **623.98 ms** (95.05 MiB) | **545.61 ms** (339.34 MiB) | **127.76 ms** (323.95 MiB) | **196.35 ms** (672.26 MiB) | **110.54 ms** (147.67 MiB) | **34.12 ms** (242.00 MiB) | **86.61 ms** (84.37 MiB) | **627.39 ms** (22.81 MiB) |
| `13_bv_xor_swap` | bitvec | **1.20 ms** (3.50 MiB) | **2.06 ms** (3.50 MiB) | **4.59 ms** (5.12 MiB) | — | **40.64 ms** (46.04 MiB) | **625.36 ms** (95.01 MiB) | **550.63 ms** (340.02 MiB) | **106.15 ms** (321.91 MiB) | **185.27 ms** (672.22 MiB) | **151.84 ms** (189.64 MiB) | **45.42 ms** (264.02 MiB) | **90.77 ms** (96.27 MiB) | **29.98 ms** (22.71 MiB) |
| `14_binary_search_bounds` | loop | **1.62 ms** (3.88 MiB) | **2.51 ms** (3.88 MiB) | **4.93 ms** (4.75 MiB) | — | **1841.04 ms** (105.22 MiB) | **702.44 ms** (100.56 MiB) | **532.39 ms** (348.80 MiB) | **238.50 ms** (343.42 MiB) | **278.44 ms** (671.54 MiB) | **150.03 ms** (184.20 MiB) | **41.70 ms** (263.89 MiB) | **148.50 ms** (156.46 MiB) | **80.27 ms** (22.75 MiB) |
| `15_bmc_popcount_bound` | bmc | **4.75 ms** (4.25 MiB) | **5.13 ms** (4.25 MiB) | **6.11 ms** (4.88 MiB) | **19.26 ms** (65.09 MiB) | **50.34 ms** (49.75 MiB) | **723.17 ms** (99.82 MiB) | **586.99 ms** (340.78 MiB) | **370.53 ms** (391.84 MiB) | **327.27 ms** (716.70 MiB) | **177.37 ms** (211.46 MiB) | **44.94 ms** (263.89 MiB) | **59.16 ms** (61.52 MiB) | **33.74 ms** (22.73 MiB) |
| `16_concrete_gcd_lcm` | concrete | **1.50 ms** (4.50 MiB) | **2.16 ms** (4.50 MiB) | **4.51 ms** (5.38 MiB) | **17.77 ms** (65.79 MiB) | **53.19 ms** (54.72 MiB) | **703.89 ms** (104.63 MiB) | **540.06 ms** (339.83 MiB) | **116.20 ms** (325.75 MiB) | **190.74 ms** (675.06 MiB) | **27.87 ms** (44.06 MiB) | **15.59 ms** (219.14 MiB) | **62.45 ms** (62.43 MiB) | **31.77 ms** (22.77 MiB) |
| `17_neg_overflow_midpoint` | negative | **1.57 ms** (6.75 MiB) | **2.63 ms** (6.75 MiB) | **4.55 ms** (5.00 MiB) | — | **39.85 ms** (49.16 MiB) | **659.41 ms** (95.65 MiB) | **515.56 ms** (344.63 MiB) | **106.30 ms** (321.65 MiB) | **183.68 ms** (673.01 MiB) | **128.65 ms** (165.83 MiB) | **40.40 ms** (251.90 MiB) | **59.01 ms** (63.03 MiB) | **31.65 ms** (22.79 MiB) |
| `18_neg_oob_index` | negative | **1.44 ms** (4.00 MiB) | **2.14 ms** (4.00 MiB) | **4.15 ms** (5.00 MiB) | **17.58 ms** (66.30 MiB) | **33.21 ms** (45.14 MiB) | **661.71 ms** (95.53 MiB) | **505.09 ms** (343.79 MiB) | **117.49 ms** (321.52 MiB) | **184.71 ms** (671.97 MiB) | **125.10 ms** (161.42 MiB) | **35.38 ms** (244.02 MiB) | **80.91 ms** (99.77 MiB) | **30.61 ms** (22.64 MiB) |

## Geometric-Mean Ratio vs Dewdrop (`--prove-only`)

| Verifier | Geo-mean time vs Dewdrop | Cases compared |
| --- | ---: | ---: |
| Dewdrop (`dew prove`) | 1.46x | 18/18 |
| Dewdrop (Lean 4) | 2.72x | 18/18 |
| Blood (`blood check`) | 12.02x | 9/18 |
| CleverLang (`clever prove`) | 65.93x | 18/18 |
| Dafny | 366.73x | 18/18 |
| Verus (Rust) | 292.74x | 18/18 |
| Lean 4 | 88.08x | 18/18 |
| slean (Lean 4) | 121.59x | 18/18 |
| bee-lean (Lean 4) | 56.15x | 18/18 |
| Doppio (Lean 4) | 17.86x | 18/18 |
| Rocq | 41.89x | 18/18 |
| CBMC (C) | 25.81x | 18/18 |

## Scale Benchmark: Full `self_host/` Compiler (115 files, 0 `assume`s)

- `dewdrop-dew --prove-only --prove-strict` (115 files, zero emitted bytes): **2429.63 ms** median (min 2417.18 ms, max 2481.21 ms), peak RSS **37.00 MiB**
