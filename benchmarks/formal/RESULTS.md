# Dewdrop Formal Verification Benchmarks

Measured on `x86_64` (linux-x86_64), `7` runs after `1` warmup (cold CLI process invocation, prove-only mode with zero codegen where supported).

## Toolchains

| Verifier | Status | Version |
| --- | --- | --- |
| Dewdrop (`--prove-only`) | measured | `dewdrop 0.6.0 (self-hosted)` |
| Dewdrop (`dew prove`) | measured | `dewdrop 0.6.0 (self-hosted)` |
| Dewdrop (Lean 4) | measured | `dewdrop 0.6.0 (self-hosted)` |
| CleverLang (`clever prove`) | measured | `clever 0.4.2 (build cleverlang 356a17f5+dirty, cleverc e725e96, 2026-12-22, std sha256:c7bdb6858a293dea4dbb8ee20e30bd30110873a8e0b319bfce8592a119b0d56e)` |
| Dafny | measured | `4.11.0+fcb2042d6d043a2634f0854338c08feeaaaf4ae2` |
| Verus (Rust) | measured | `Verus 0.2026.12.20.7c69201` |
| Kani (Rust) | not installed | `—` |
| Lean 4 | measured | `Lean (version 4.37.1, x86_64-unknown-linux-gnu, commit 6be762c4573d467cf3159beda61a8e74cc269a36, Release)` |
| slean (Lean 4) | measured | `slean 1.12.0 (Lean 4.37.0)` |
| bee-lean (Lean 4) | measured | `bee-lean 1.1.0 (7dba70b)` |
| Doppio (Lean 4) | measured | `doppio release-20261224 (x86_64 verified asm)` |
| CBMC (C) | measured | `6.11.0 (cbmc-6.11.0)` |
| Frama-C / WP (C) | not installed | `—` |

## Verification Latency (median ms) & Peak RSS (MiB)

| Benchmark | Class | Dewdrop (`--prove-only`) | Dewdrop (`dew prove`) | Dewdrop (Lean 4) | CleverLang (`clever prove`) | Dafny | Verus (Rust) | Lean 4 | slean (Lean 4) | bee-lean (Lean 4) | Doppio (Lean 4) | CBMC (C) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `01_clamp_bounds` | contract | **1.63 ms** (4.20 MiB) | **1.94 ms** (4.20 MiB) | **2.21 ms** (4.45 MiB) | **63.68 ms** (53.09 MiB) | **690.09 ms** (96.25 MiB) | **527.14 ms** (342.45 MiB) | **138.05 ms** (328.08 MiB) | **206.32 ms** (674.05 MiB) | **120.17 ms** (153.45 MiB) | **36.97 ms** (246.02 MiB) | **32.54 ms** (22.75 MiB) |
| `02_checked_div_safety` | contract | **1.40 ms** (4.20 MiB) | **1.82 ms** (4.20 MiB) | **1.40 ms** (4.07 MiB) | **132.29 ms** (81.04 MiB) | **667.51 ms** (95.18 MiB) | **547.06 ms** (343.33 MiB) | **136.21 ms** (325.41 MiB) | **193.97 ms** (674.43 MiB) | **121.27 ms** (154.30 MiB) | **37.91 ms** (242.02 MiB) | **38.45 ms** (22.71 MiB) |
| `03_minmax_relational` | contract | **1.73 ms** (4.39 MiB) | **2.31 ms** (4.39 MiB) | **2.89 ms** (4.57 MiB) | **63.63 ms** (58.62 MiB) | **736.61 ms** (95.39 MiB) | **533.11 ms** (342.26 MiB) | **139.38 ms** (331.63 MiB) | **198.29 ms** (673.21 MiB) | **120.08 ms** (152.46 MiB) | **39.94 ms** (244.02 MiB) | **61.88 ms** (22.64 MiB) |
| `04_array_sum_loop` | loop | **1.50 ms** (4.32 MiB) | **1.89 ms** (4.32 MiB) | **1.32 ms** (4.07 MiB) | **420.65 ms** (81.89 MiB) | **753.73 ms** (99.14 MiB) | **588.64 ms** (348.45 MiB) | **155.00 ms** (332.60 MiB) | **229.14 ms** (672.45 MiB) | **125.69 ms** (160.05 MiB) | **36.09 ms** (242.02 MiB) | **36.80 ms** (22.80 MiB) |
| `05_find_first_loop` | loop | **1.55 ms** (4.45 MiB) | **1.95 ms** (4.45 MiB) | **1.43 ms** (3.95 MiB) | **465.85 ms** (80.33 MiB) | **726.08 ms** (99.76 MiB) | **561.12 ms** (348.14 MiB) | **167.72 ms** (332.93 MiB) | **231.30 ms** (672.07 MiB) | **148.65 ms** (174.50 MiB) | **41.12 ms** (264.02 MiB) | **43.50 ms** (22.78 MiB) |
| `06_gcd_termination` | loop | **1.33 ms** (4.07 MiB) | **1.82 ms** (4.07 MiB) | **1.31 ms** (3.95 MiB) | **2096.37 ms** (2753.21 MiB) | **688.45 ms** (95.86 MiB) | **529.95 ms** (339.73 MiB) | **127.01 ms** (326.60 MiB) | **217.12 ms** (673.61 MiB) | **29.28 ms** (44.92 MiB) | **14.10 ms** (201.14 MiB) | **193.54 ms** (32.78 MiB) |
| `07_bmc_ascii_disjoint` | bmc | **1.93 ms** (4.57 MiB) | **2.39 ms** (4.57 MiB) | **2.48 ms** (4.57 MiB) | **35.12 ms** (45.52 MiB) | **674.51 ms** (95.80 MiB) | **549.26 ms** (341.07 MiB) | **141.10 ms** (328.00 MiB) | **205.66 ms** (673.26 MiB) | **60.58 ms** (90.30 MiB) | **16.35 ms** (221.14 MiB) | **29.23 ms** (22.64 MiB) |
| `08_bmc_bitmask_cover` | bmc | **18.34 ms** (4.45 MiB) | **19.12 ms** (4.45 MiB) | **10.80 ms** (4.32 MiB) | **38.82 ms** (45.61 MiB) | **700.19 ms** (100.06 MiB) | **549.91 ms** (340.85 MiB) | **1668.94 ms** (603.99 MiB) | **903.27 ms** (908.68 MiB) | **289.57 ms** (253.48 MiB) | **90.36 ms** (306.02 MiB) | **29.59 ms** (22.71 MiB) |
| `09_concrete_fib_proof` | concrete | **1.51 ms** (4.57 MiB) | **1.99 ms** (4.70 MiB) | **1.40 ms** (4.70 MiB) | **149.39 ms** (56.16 MiB) | **757.87 ms** (100.25 MiB) | **537.99 ms** (339.41 MiB) | **128.00 ms** (325.06 MiB) | **192.96 ms** (671.57 MiB) | **35.47 ms** (55.69 MiB) | **16.25 ms** (223.14 MiB) | **33.61 ms** (22.77 MiB) |
| `10_neg_bad_postcondition` | negative | **1.77 ms** (7.32 MiB) | **2.35 ms** (7.32 MiB) | **1.67 ms** (4.32 MiB) | **33.66 ms** (46.61 MiB) | **669.67 ms** (95.55 MiB) | **501.37 ms** (343.86 MiB) | **128.09 ms** (321.53 MiB) | **186.65 ms** (672.85 MiB) | **129.51 ms** (160.33 MiB) | **37.05 ms** (241.90 MiB) | **28.36 ms** (22.68 MiB) |
| `11_abs_diff_bounds` | contract | **1.48 ms** (4.32 MiB) | **2.06 ms** (4.32 MiB) | **3.95 ms** (4.45 MiB) | **45.70 ms** (56.05 MiB) | **703.06 ms** (100.34 MiB) | **520.79 ms** (340.29 MiB) | **165.09 ms** (331.59 MiB) | **210.33 ms** (673.50 MiB) | **122.83 ms** (163.36 MiB) | **40.85 ms** (308.02 MiB) | **63.75 ms** (22.62 MiB) |
| `12_ring_poly_identity` | algebra | **1.48 ms** (4.20 MiB) | **1.85 ms** (4.20 MiB) | **1.53 ms** (4.20 MiB) | **2271.01 ms** (2754.87 MiB) | **662.16 ms** (95.04 MiB) | **554.19 ms** (339.40 MiB) | **137.78 ms** (325.83 MiB) | **194.75 ms** (674.54 MiB) | **113.20 ms** (147.67 MiB) | **34.75 ms** (242.02 MiB) | **635.51 ms** (22.62 MiB) |
| `13_bv_xor_swap` | bitvec | **1.35 ms** (3.95 MiB) | **1.64 ms** (3.95 MiB) | **1.92 ms** (4.39 MiB) | **39.60 ms** (45.99 MiB) | **619.25 ms** (95.19 MiB) | **560.99 ms** (340.04 MiB) | **113.49 ms** (321.76 MiB) | **188.80 ms** (672.23 MiB) | **155.59 ms** (189.58 MiB) | **44.72 ms** (264.02 MiB) | **29.36 ms** (22.75 MiB) |
| `14_binary_search_bounds` | loop | **1.62 ms** (4.32 MiB) | **2.25 ms** (4.32 MiB) | **1.73 ms** (4.07 MiB) | **1835.37 ms** (105.18 MiB) | **706.97 ms** (100.06 MiB) | **556.78 ms** (348.78 MiB) | **225.99 ms** (343.70 MiB) | **282.23 ms** (672.28 MiB) | **146.72 ms** (184.25 MiB) | **41.77 ms** (264.02 MiB) | **78.85 ms** (22.80 MiB) |
| `15_bmc_popcount_bound` | bmc | **4.36 ms** (4.57 MiB) | **4.88 ms** (4.57 MiB) | **3.42 ms** (4.45 MiB) | **50.16 ms** (50.96 MiB) | **693.83 ms** (99.64 MiB) | **586.79 ms** (340.80 MiB) | **418.78 ms** (388.25 MiB) | **348.99 ms** (718.96 MiB) | **175.30 ms** (211.45 MiB) | **45.84 ms** (264.02 MiB) | **30.34 ms** (22.79 MiB) |
| `16_concrete_gcd_lcm` | concrete | **1.64 ms** (4.82 MiB) | **2.02 ms** (4.82 MiB) | **1.86 ms** (4.70 MiB) | **53.12 ms** (54.55 MiB) | **703.17 ms** (104.65 MiB) | **535.25 ms** (339.89 MiB) | **133.13 ms** (325.68 MiB) | **215.45 ms** (672.68 MiB) | **27.40 ms** (44.00 MiB) | **16.02 ms** (219.14 MiB) | **30.08 ms** (22.79 MiB) |
| `17_neg_overflow_midpoint` | negative | **1.80 ms** (7.32 MiB) | **2.18 ms** (7.32 MiB) | **1.63 ms** (4.32 MiB) | **39.15 ms** (49.39 MiB) | **707.66 ms** (95.55 MiB) | **501.92 ms** (344.65 MiB) | **115.03 ms** (321.51 MiB) | **190.55 ms** (673.11 MiB) | **131.00 ms** (166.07 MiB) | **37.38 ms** (251.89 MiB) | **32.17 ms** (22.70 MiB) |
| `18_neg_oob_index` | negative | **1.38 ms** (4.32 MiB) | **1.90 ms** (4.32 MiB) | **1.50 ms** (4.32 MiB) | **32.81 ms** (45.05 MiB) | **649.90 ms** (95.47 MiB) | **528.15 ms** (343.77 MiB) | **106.55 ms** (321.48 MiB) | **189.64 ms** (672.55 MiB) | **130.01 ms** (161.46 MiB) | **37.72 ms** (243.89 MiB) | **30.88 ms** (22.77 MiB) |

## Geometric-Mean Ratio vs Dewdrop (`--prove-only`)

| Verifier | Geo-mean time vs Dewdrop | Cases compared |
| --- | ---: | ---: |
| Dewdrop (`dew prove`) | 1.26x | 18/18 |
| Dewdrop (Lean 4) | 1.09x | 18/18 |
| CleverLang (`clever prove`) | 64.74x | 18/18 |
| Dafny | 366.66x | 18/18 |
| Verus (Rust) | 286.44x | 18/18 |
| Lean 4 | 89.52x | 18/18 |
| slean (Lean 4) | 122.23x | 18/18 |
| bee-lean (Lean 4) | 54.90x | 18/18 |
| Doppio (Lean 4) | 17.71x | 18/18 |
| CBMC (C) | 25.23x | 18/18 |

## Scale Benchmark: Full `self_host/` Compiler (115 files, 0 `assume`s)

- `dewdrop-dew --prove-only --prove-strict` (115 files, zero emitted bytes): **4405.39 ms** median (min 4288.27 ms, max 4602.21 ms), peak RSS **40.06 MiB**
