# Dewdrop Formal Verification Benchmarks

Measured on `x86_64` (linux-x86_64), `5` runs after `1` warmup (cold CLI process invocation, prove-only mode with zero codegen where supported).

## Toolchains

| Verifier | Status | Version |
| --- | --- | --- |
| Dewdrop (`--prove-only`) | measured | `dewdrop 0.8.0 (self-hosted)` |
| Dewdrop (`dew prove`) | measured | `dewdrop 0.8.0 (self-hosted)` |
| Dewdrop (Lean 4) | measured | `dewdrop 0.8.0 (self-hosted)` |
| Blood (`blood check`) | measured | `blood 0.0.26 (#9278c48e, store vintage #33f2e756)` |
| CleverLang (`clever prove`) | measured | `clever 0.4.2 (build cleverlang 356a17f5+dirty, cleverc e725e96, 2026-12-22, std sha256:c7bdb6858a293dea4dbb8ee20e30bd30110873a8e0b319bfce8592a119b0d56e)` |
| Dafny | measured | `4.11.0+fcb2042d6d043a2634f0854338c08feeaaaf4ae2` |
| Verus (Rust) | measured | `Verus 0.2026.12.20.7c69201` |
| Kani (Rust) | not installed | `—` |
| Lean 4 | measured | `Lean (version 4.37.1, x86_64-unknown-linux-gnu, commit 6be762c4573d467cf3159beda61a8e74cc269a36, Release)` |
| Leaner (Lean 4) | measured | `Leaner 0.7.0 (Lean 4.35.0)` |
| Leap (Lean 4) | measured | `leap 4.37-0.18 (8d38275314, Lean 4.37.1, artifact format 3a367801)` |
| slean (Lean 4) | measured | `slean 1.12.0 (Lean 4.37.0)` |
| Leap Kernel (Lean 4) | measured | `leap-kernel 0.1.0 (a44b537)` |
| bee-lean (Lean 4) | measured | `bee-lean 1.1.0 (7dba70b)` |
| Doppio (Lean 4) | measured | `doppio release-20261224 (x86_64 verified asm)` |
| Rocq | measured | `The Rocq Prover, version 9.3.0` |
| CBMC (C) | measured | `6.11.0 (cbmc-6.11.0)` |
| Frama-C / WP (C) | not installed | `—` |

## Verification Latency (median ms) & Peak RSS (MiB)

| Benchmark | Class | Dewdrop (`--prove-only`) | Dewdrop (`dew prove`) | Dewdrop (Lean 4) | Blood (`blood check`) | CleverLang (`clever prove`) | Dafny | Verus (Rust) | Lean 4 | Leaner (Lean 4) | Leap (Lean 4) | slean (Lean 4) | Leap Kernel (Lean 4) | bee-lean (Lean 4) | Doppio (Lean 4) | Rocq | CBMC (C) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `01_clamp_bounds` | contract | **1.52 ms** (3.75 MiB) | **2.29 ms** (3.75 MiB) | **1.90 ms** (4.88 MiB) | — | **63.45 ms** (53.30 MiB) | **669.33 ms** (96.07 MiB) | **525.33 ms** (342.38 MiB) | **143.26 ms** (327.92 MiB) | **177.38 ms** (466.20 MiB) | **294.41 ms** (487.80 MiB) | **315.92 ms** (662.17 MiB) | **56.70 ms** (245.02 MiB) | **116.51 ms** (153.33 MiB) | **41.19 ms** (245.96 MiB) | **66.15 ms** (72.91 MiB) | **31.17 ms** (22.79 MiB) |
| `02_checked_div_safety` | contract | **1.35 ms** (3.88 MiB) | **2.17 ms** (3.88 MiB) | **1.43 ms** (4.50 MiB) | **69.81 ms** (62.06 MiB) | **139.39 ms** (81.19 MiB) | **648.14 ms** (95.22 MiB) | **546.79 ms** (343.33 MiB) | **128.42 ms** (325.54 MiB) | **175.74 ms** (464.25 MiB) | **292.21 ms** (485.20 MiB) | **254.83 ms** (662.87 MiB) | **57.85 ms** (222.96 MiB) | **124.75 ms** (154.11 MiB) | **36.64 ms** (241.96 MiB) | **86.48 ms** (106.72 MiB) | **34.62 ms** (22.77 MiB) |
| `03_minmax_relational` | contract | **1.58 ms** (3.75 MiB) | **2.17 ms** (3.75 MiB) | **3.43 ms** (4.88 MiB) | — | **64.34 ms** (58.82 MiB) | **665.34 ms** (95.64 MiB) | **535.87 ms** (342.38 MiB) | **140.99 ms** (329.68 MiB) | **182.60 ms** (468.20 MiB) | **284.92 ms** (488.59 MiB) | **247.25 ms** (663.43 MiB) | **57.83 ms** (235.05 MiB) | **123.99 ms** (152.31 MiB) | **35.85 ms** (243.96 MiB) | **67.83 ms** (74.65 MiB) | **54.82 ms** (22.72 MiB) |
| `04_array_sum_loop` | loop | **1.45 ms** (3.88 MiB) | **2.05 ms** (3.88 MiB) | **1.60 ms** (4.38 MiB) | — | **441.17 ms** (81.98 MiB) | **676.73 ms** (99.34 MiB) | **545.74 ms** (348.89 MiB) | **167.69 ms** (332.37 MiB) | **207.64 ms** (469.72 MiB) | **316.41 ms** (516.58 MiB) | **319.56 ms** (677.03 MiB) | **53.15 ms** (241.09 MiB) | **125.53 ms** (159.79 MiB) | **39.20 ms** (241.96 MiB) | **78.42 ms** (88.55 MiB) | **36.09 ms** (22.72 MiB) |
| `05_find_first_loop` | loop | **1.43 ms** (3.88 MiB) | **2.24 ms** (3.88 MiB) | **1.68 ms** (4.25 MiB) | — | **506.12 ms** (80.37 MiB) | **688.33 ms** (99.66 MiB) | **558.06 ms** (348.31 MiB) | **164.32 ms** (333.09 MiB) | **208.75 ms** (469.97 MiB) | **310.53 ms** (516.82 MiB) | **273.01 ms** (664.01 MiB) | **61.12 ms** (253.13 MiB) | **144.64 ms** (174.14 MiB) | **41.21 ms** (263.96 MiB) | **86.07 ms** (89.04 MiB) | **43.20 ms** (22.70 MiB) |
| `06_gcd_termination` | loop | **1.20 ms** (3.75 MiB) | **1.97 ms** (3.75 MiB) | **1.43 ms** (4.25 MiB) | — | **2343.74 ms** (2752.48 MiB) | **660.81 ms** (95.72 MiB) | **537.30 ms** (339.79 MiB) | **126.52 ms** (326.60 MiB) | **195.48 ms** (464.79 MiB) | **294.50 ms** (510.55 MiB) | **329.58 ms** (662.05 MiB) | **20.60 ms** (100.59 MiB) | **32.67 ms** (44.61 MiB) | **14.68 ms** (201.08 MiB) | **77.00 ms** (80.27 MiB) | **173.21 ms** (32.84 MiB) |
| `07_bmc_ascii_disjoint` | bmc | **1.51 ms** (4.00 MiB) | **2.29 ms** (4.00 MiB) | **1.82 ms** (4.62 MiB) | **19.34 ms** (62.25 MiB) | **35.37 ms** (45.54 MiB) | **657.24 ms** (95.46 MiB) | **531.18 ms** (341.20 MiB) | **136.47 ms** (328.00 MiB) | **195.72 ms** (466.29 MiB) | **305.62 ms** (495.63 MiB) | **222.49 ms** (664.55 MiB) | **30.45 ms** (116.43 MiB) | **63.41 ms** (90.17 MiB) | **16.63 ms** (221.08 MiB) | **57.58 ms** (59.58 MiB) | **30.27 ms** (22.77 MiB) |
| `08_bmc_bitmask_cover` | bmc | **5.20 ms** (4.00 MiB) | **5.75 ms** (4.00 MiB) | **3.39 ms** (4.38 MiB) | **23.01 ms** (62.21 MiB) | **38.58 ms** (45.55 MiB) | **697.56 ms** (99.68 MiB) | **559.14 ms** (341.14 MiB) | **1705.41 ms** (603.79 MiB) | **1000.64 ms** (676.95 MiB) | **1523.29 ms** (484.18 MiB) | **967.23 ms** (898.00 MiB) | **897.66 ms** (479.03 MiB) | **319.51 ms** (253.24 MiB) | **97.03 ms** (305.95 MiB) | **62.34 ms** (59.77 MiB) | **30.27 ms** (22.80 MiB) |
| `09_concrete_fib_proof` | concrete | **1.33 ms** (4.25 MiB) | **2.02 ms** (4.25 MiB) | **1.62 ms** (5.00 MiB) | **21.03 ms** (61.96 MiB) | **161.66 ms** (56.66 MiB) | **738.43 ms** (100.19 MiB) | **544.97 ms** (339.33 MiB) | **118.25 ms** (325.27 MiB) | **151.00 ms** (464.48 MiB) | **282.40 ms** (499.36 MiB) | **212.22 ms** (663.12 MiB) | **25.98 ms** (110.62 MiB) | **38.10 ms** (55.15 MiB) | **15.87 ms** (223.08 MiB) | **56.76 ms** (61.40 MiB) | **34.64 ms** (22.77 MiB) |
| `10_neg_bad_postcondition` | negative | **1.54 ms** (6.50 MiB) | **2.20 ms** (6.50 MiB) | **1.50 ms** (4.62 MiB) | **19.08 ms** (63.94 MiB) | **33.07 ms** (44.97 MiB) | **666.65 ms** (95.71 MiB) | **512.11 ms** (343.87 MiB) | **106.55 ms** (321.56 MiB) | **149.86 ms** (461.23 MiB) | **262.35 ms** (470.45 MiB) | **199.64 ms** (678.85 MiB) | **54.50 ms** (235.03 MiB) | **129.15 ms** (160.21 MiB) | **36.71 ms** (241.96 MiB) | **67.56 ms** (71.82 MiB) | **29.84 ms** (22.77 MiB) |
| `11_abs_diff_bounds` | contract | **1.61 ms** (4.00 MiB) | **2.46 ms** (4.00 MiB) | **3.65 ms** (4.50 MiB) | — | **47.25 ms** (57.08 MiB) | **692.46 ms** (100.42 MiB) | **531.23 ms** (340.14 MiB) | **164.66 ms** (329.98 MiB) | **192.15 ms** (466.61 MiB) | **280.00 ms** (485.86 MiB) | **229.54 ms** (662.21 MiB) | **52.82 ms** (235.21 MiB) | **128.71 ms** (163.05 MiB) | **41.22 ms** (307.96 MiB) | **81.36 ms** (93.88 MiB) | **63.83 ms** (22.70 MiB) |
| `12_ring_poly_identity` | algebra | **1.44 ms** (3.88 MiB) | **2.17 ms** (3.88 MiB) | **1.41 ms** (4.50 MiB) | **189.89 ms** (61.83 MiB) | **2289.79 ms** (2753.67 MiB) | **623.98 ms** (95.05 MiB) | **545.61 ms** (339.34 MiB) | **156.68 ms** (325.88 MiB) | **156.95 ms** (462.72 MiB) | **266.55 ms** (474.74 MiB) | **206.50 ms** (662.93 MiB) | **56.67 ms** (230.95 MiB) | **113.22 ms** (147.48 MiB) | **39.03 ms** (241.96 MiB) | **80.44 ms** (84.20 MiB) | **627.39 ms** (22.81 MiB) |
| `13_bv_xor_swap` | bitvec | **1.36 ms** (3.50 MiB) | **1.98 ms** (3.50 MiB) | **1.74 ms** (4.38 MiB) | — | **45.58 ms** (44.48 MiB) | **625.36 ms** (95.01 MiB) | **550.63 ms** (340.02 MiB) | **113.36 ms** (321.93 MiB) | **149.68 ms** (461.73 MiB) | **261.35 ms** (470.57 MiB) | **197.59 ms** (662.27 MiB) | **68.84 ms** (275.30 MiB) | **159.61 ms** (189.44 MiB) | **55.07 ms** (263.96 MiB) | **87.74 ms** (96.40 MiB) | **29.98 ms** (22.71 MiB) |
| `14_binary_search_bounds` | loop | **1.83 ms** (3.88 MiB) | **2.35 ms** (3.88 MiB) | **1.94 ms** (4.38 MiB) | — | **2023.52 ms** (104.99 MiB) | **702.44 ms** (100.56 MiB) | **532.39 ms** (348.80 MiB) | **237.95 ms** (343.59 MiB) | **274.68 ms** (474.96 MiB) | **347.45 ms** (522.04 MiB) | **284.65 ms** (662.33 MiB) | **60.96 ms** (239.09 MiB) | **156.02 ms** (183.93 MiB) | **45.91 ms** (263.96 MiB) | **141.58 ms** (156.50 MiB) | **80.27 ms** (22.75 MiB) |
| `15_bmc_popcount_bound` | bmc | **1.73 ms** (4.12 MiB) | **2.77 ms** (4.12 MiB) | **2.38 ms** (4.38 MiB) | **21.33 ms** (62.23 MiB) | **51.48 ms** (50.27 MiB) | **723.17 ms** (99.82 MiB) | **586.99 ms** (340.78 MiB) | **419.69 ms** (387.90 MiB) | **316.89 ms** (500.89 MiB) | **429.24 ms** (484.81 MiB) | **355.40 ms** (705.67 MiB) | **153.05 ms** (267.23 MiB) | **187.36 ms** (211.12 MiB) | **48.24 ms** (263.95 MiB) | **59.63 ms** (61.61 MiB) | **33.74 ms** (22.73 MiB) |
| `16_concrete_gcd_lcm` | concrete | **1.66 ms** (4.38 MiB) | **2.49 ms** (4.38 MiB) | **1.51 ms** (4.88 MiB) | **18.42 ms** (62.87 MiB) | **55.04 ms** (56.21 MiB) | **703.89 ms** (104.63 MiB) | **540.06 ms** (339.83 MiB) | **134.07 ms** (327.63 MiB) | **163.82 ms** (464.69 MiB) | **275.14 ms** (501.89 MiB) | **206.19 ms** (662.12 MiB) | **24.66 ms** (104.46 MiB) | **29.30 ms** (43.86 MiB) | **16.98 ms** (219.08 MiB) | **60.90 ms** (62.48 MiB) | **31.77 ms** (22.77 MiB) |
| `17_neg_overflow_midpoint` | negative | **1.78 ms** (6.62 MiB) | **2.60 ms** (6.62 MiB) | **1.71 ms** (4.75 MiB) | — | **36.96 ms** (49.28 MiB) | **659.41 ms** (95.65 MiB) | **515.56 ms** (344.63 MiB) | **118.18 ms** (321.54 MiB) | **168.29 ms** (461.42 MiB) | **259.00 ms** (470.95 MiB) | **196.66 ms** (664.24 MiB) | **55.96 ms** (230.99 MiB) | **147.55 ms** (165.76 MiB) | **38.99 ms** (251.96 MiB) | **62.00 ms** (63.18 MiB) | **31.65 ms** (22.79 MiB) |
| `18_neg_oob_index` | negative | **1.58 ms** (3.88 MiB) | **2.22 ms** (3.88 MiB) | **1.57 ms** (4.62 MiB) | **19.68 ms** (64.04 MiB) | **33.20 ms** (45.13 MiB) | **661.71 ms** (95.53 MiB) | **505.09 ms** (343.79 MiB) | **113.60 ms** (321.61 MiB) | **146.31 ms** (461.21 MiB) | **256.87 ms** (470.63 MiB) | **195.70 ms** (661.87 MiB) | **55.63 ms** (235.00 MiB) | **130.67 ms** (161.39 MiB) | **36.89 ms** (243.96 MiB) | **80.55 ms** (99.69 MiB) | **30.61 ms** (22.64 MiB) |
| `19_leap_borrow` | contract | **1.51 ms** (4.00 MiB) | **2.20 ms** (4.00 MiB) | — | — | — | — | — | **140.63 ms** (323.40 MiB) | **182.51 ms** (461.97 MiB) | **269.70 ms** (476.65 MiB) | **213.14 ms** (660.92 MiB) | **53.15 ms** (235.26 MiB) | **138.21 ms** (163.50 MiB) | **40.29 ms** (251.96 MiB) | — | — |
| `20_leap_enumeration` | concrete | **1.66 ms** (4.25 MiB) | **2.25 ms** (4.25 MiB) | — | — | — | — | — | **141.62 ms** (330.81 MiB) | **184.06 ms** (469.84 MiB) | **288.00 ms** (497.46 MiB) | **221.26 ms** (662.30 MiB) | **59.25 ms** (245.27 MiB) | **163.34 ms** (205.18 MiB) | **45.34 ms** (299.96 MiB) | — | — |
| `21_leap_trace` | concrete | **1.73 ms** (4.38 MiB) | **2.55 ms** (4.38 MiB) | — | — | — | — | — | **139.78 ms** (325.88 MiB) | **183.14 ms** (469.36 MiB) | **273.43 ms** (504.21 MiB) | **206.79 ms** (661.55 MiB) | **22.87 ms** (107.04 MiB) | **33.77 ms** (49.91 MiB) | **15.24 ms** (197.08 MiB) | — | — |
| `22_leap_probe` | kernel | — | — | — | — | — | — | — | **262.47 ms** (369.28 MiB) | **350.19 ms** (507.12 MiB) | **385.19 ms** (572.41 MiB) | **286.83 ms** (663.21 MiB) | **16.06 ms** (85.68 MiB) | **26.84 ms** (41.68 MiB) | **9.70 ms** (166.33 MiB) | — | — |
| `23_leap_tail` | kernel | — | — | — | — | — | — | — | **289.52 ms** (362.31 MiB) | **324.12 ms** (497.62 MiB) | **432.38 ms** (566.46 MiB) | **394.81 ms** (661.57 MiB) | **12.32 ms** (74.19 MiB) | **13.30 ms** (23.43 MiB) | **9.08 ms** (160.33 MiB) | — | — |
| `24_leap_probe_depth` | kernel | **1.32 ms** (3.62 MiB) | **2.08 ms** (3.62 MiB) | — | — | — | — | — | **365.22 ms** (345.87 MiB) | **345.87 ms** (484.52 MiB) | **6815.33 ms** (502.12 MiB) | **237.15 ms** (662.26 MiB) | **2406.25 ms** (1202.59 MiB) | **18.98 ms** (28.51 MiB) | **9.07 ms** (164.33 MiB) | — | — |
| `25_leap_same_head` | kernel | — | — | — | — | — | — | — | **173.46 ms** (328.11 MiB) | **175.93 ms** (468.24 MiB) | **323.46 ms** (492.53 MiB) | **205.39 ms** (662.56 MiB) | **41.13 ms** (83.28 MiB) | **12030.74 ms** (1927.88 MiB) | **8.28 ms** (150.33 MiB) | — | — |
| `26_leap_same_head_body` | kernel | — | — | — | — | — | — | — | **219.70 ms** (331.92 MiB) | **188.41 ms** (471.38 MiB) | **316.94 ms** (500.03 MiB) | **213.48 ms** (663.80 MiB) | **27.77 ms** (77.81 MiB) | **11965.83 ms** (1935.34 MiB) | **8.36 ms** (152.33 MiB) | — | — |
| `27_leap_same_head_stuck` | kernel | — | — | — | — | — | — | — | **165.10 ms** (326.27 MiB) | **179.13 ms** (468.11 MiB) | **386.77 ms** (492.44 MiB) | **204.20 ms** (664.60 MiB) | **46.45 ms** (85.65 MiB) | **11647.86 ms** (1945.76 MiB) | **8.38 ms** (148.34 MiB) | — | — |
| `28_leaner_list_reverse` | inductive | — | — | — | — | — | — | — | **112.17 ms** (322.68 MiB) | **148.11 ms** (461.92 MiB) | **298.85 ms** (474.88 MiB) | **196.69 ms** (663.88 MiB) | **11.58 ms** (66.09 MiB) | **13.40 ms** (22.30 MiB) | **8.89 ms** (156.33 MiB) | — | — |
| `29_leaner_nat_parity` | algebra | **1.42 ms** (4.38 MiB) | **2.07 ms** (4.38 MiB) | — | — | — | — | — | **146.06 ms** (325.36 MiB) | **210.08 ms** (464.59 MiB) | **277.81 ms** (478.12 MiB) | **214.42 ms** (663.89 MiB) | **55.61 ms** (233.11 MiB) | **155.85 ms** (163.40 MiB) | **46.09 ms** (253.96 MiB) | — | — |
| `30_leaner_mod_linear` | contract | **1.60 ms** (4.38 MiB) | **2.10 ms** (4.38 MiB) | — | — | — | — | — | **155.87 ms** (329.01 MiB) | **182.38 ms** (464.35 MiB) | **259.51 ms** (473.70 MiB) | **213.88 ms** (664.27 MiB) | **54.86 ms** (243.07 MiB) | **162.38 ms** (168.20 MiB) | **41.73 ms** (301.96 MiB) | — | — |
| `31_leaner_aux_chain` | kernel | — | — | — | — | — | — | — | **119.56 ms** (320.66 MiB) | **151.51 ms** (460.79 MiB) | **260.34 ms** (471.02 MiB) | **204.19 ms** (663.77 MiB) | **3.32 ms** (20.86 MiB) | **4.86 ms** (9.61 MiB) | **6.07 ms** (106.33 MiB) | — | — |
| `32_leaner_classical_em` | kernel | — | — | **3.57 ms** (4.38 MiB) | — | — | — | — | **106.43 ms** (318.02 MiB) | **145.07 ms** (458.14 MiB) | **253.21 ms** (463.72 MiB) | **193.96 ms** (663.98 MiB) | **12.78 ms** (72.00 MiB) | **17.39 ms** (28.54 MiB) | **9.81 ms** (178.33 MiB) | — | — |
| `33_leaner_wide_inductive` | kernel | — | — | — | — | — | — | — | **207.37 ms** (328.46 MiB) | **210.15 ms** (469.16 MiB) | **301.82 ms** (493.59 MiB) | **231.85 ms** (664.10 MiB) | **7.09 ms** (28.95 MiB) | **14.04 ms** (23.78 MiB) | **7.57 ms** (136.33 MiB) | — | — |
| `34_leaner_reduction_rules` | kernel | — | — | — | — | — | — | — | **117.29 ms** (324.23 MiB) | **158.66 ms** (464.60 MiB) | **267.69 ms** (479.66 MiB) | **202.14 ms** (663.73 MiB) | **11.25 ms** (62.04 MiB) | **11.57 ms** (20.79 MiB) | **8.51 ms** (160.33 MiB) | — | — |

## Geometric-Mean Ratio vs Dewdrop (`--prove-only`)

| Verifier | Geo-mean time vs Dewdrop | Cases compared |
| --- | ---: | ---: |
| Dewdrop (`dew prove`) | 1.46x | 24/34 |
| Dewdrop (Lean 4) | 1.16x | 18/34 |
| Blood (`blood check`) | 17.16x | 9/34 |
| CleverLang (`clever prove`) | 78.38x | 18/34 |
| Dafny | 416.10x | 18/34 |
| Verus (Rust) | 332.16x | 18/34 |
| Lean 4 | 106.06x | 24/34 |
| Leaner (Lean 4) | 127.67x | 24/34 |
| Leap (Lean 4) | 220.42x | 24/34 |
| slean (Lean 4) | 157.34x | 24/34 |
| Leap Kernel (Lean 4) | 40.93x | 24/34 |
| bee-lean (Lean 4) | 63.59x | 24/34 |
| Doppio (Lean 4) | 20.64x | 24/34 |
| Rocq | 45.42x | 18/34 |
| CBMC (C) | 29.28x | 18/34 |

## Scale Benchmark: Full `self_host/` Compiler (140 files, 0 `assume`s)

- `dewdrop-dew --prove-only --prove-strict` (140 files, zero emitted bytes): **5615.49 ms** median (min 5584.69 ms, max 5659.98 ms), peak RSS **44.95 MiB**
