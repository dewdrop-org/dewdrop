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
| Leap (Lean 4) | not installed | `—` |
| slean (Lean 4) | not installed | `—` |
| Leap Kernel (Lean 4) | measured | `—` |
| bee-lean (Lean 4) | not installed | `—` |
| Doppio (Lean 4) | not installed | `—` |
| Rocq | not installed | `—` |
| CBMC (C) | not installed | `—` |
| Frama-C / WP (C) | not installed | `—` |

## Verification Latency (median ms) & Peak RSS (MiB)

| Benchmark | Class | Dewdrop (`--prove-only`) | Dewdrop (`dew prove`) | Dewdrop (Lean 4) | Blood (`blood check`) | Lean 4 | Leap Kernel (Lean 4) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `01_clamp_bounds` | contract | **4.51 ms** (4.20 MiB) | **6.94 ms** (4.20 MiB) | **4.81 ms** (4.94 MiB) | — | **479.36 ms** (240.23 MiB) | **37.17 ms** (38.33 MiB) |
| `02_checked_div_safety` | contract | **4.43 ms** (4.14 MiB) | **6.88 ms** (4.14 MiB) | **4.51 ms** (4.58 MiB) | **106.32 ms** (46.94 MiB) | **470.11 ms** (239.34 MiB) | **37.26 ms** (37.64 MiB) |
| `03_minmax_relational` | contract | **4.49 ms** (4.16 MiB) | **6.91 ms** (4.16 MiB) | **5.00 ms** (5.38 MiB) | — | **454.44 ms** (241.30 MiB) | **35.37 ms** (39.25 MiB) |
| `04_array_sum_loop` | loop | **4.48 ms** (4.42 MiB) | **6.95 ms** (4.42 MiB) | **4.59 ms** (4.62 MiB) | — | **459.55 ms** (246.83 MiB) | **35.57 ms** (42.45 MiB) |
| `05_find_first_loop` | loop | **4.58 ms** (4.52 MiB) | **7.00 ms** (4.52 MiB) | **4.69 ms** (4.53 MiB) | — | **471.52 ms** (247.94 MiB) | **42.27 ms** (47.28 MiB) |
| `06_gcd_termination` | loop | **4.36 ms** (4.05 MiB) | **6.85 ms** (4.05 MiB) | **4.41 ms** (4.23 MiB) | — | **444.59 ms** (241.53 MiB) | **10.64 ms** (17.94 MiB) |
| `07_bmc_ascii_disjoint` | bmc | **4.67 ms** (4.52 MiB) | **7.06 ms** (4.52 MiB) | **4.79 ms** (4.69 MiB) | **67.44 ms** (47.62 MiB) | **441.10 ms** (239.56 MiB) | **16.61 ms** (24.50 MiB) |
| `08_bmc_bitmask_cover` | bmc | **12.25 ms** (4.55 MiB) | **14.64 ms** (4.55 MiB) | **7.87 ms** (4.56 MiB) | **70.01 ms** (46.94 MiB) | **1900.99 ms** (515.48 MiB) | **673.17 ms** (296.83 MiB) |
| `09_concrete_fib_proof` | concrete | **4.63 ms** (4.73 MiB) | **7.14 ms** (4.73 MiB) | **4.75 ms** (5.20 MiB) | **67.87 ms** (46.84 MiB) | **439.93 ms** (239.41 MiB) | **12.49 ms** (20.61 MiB) |
| `10_neg_bad_postcondition` | negative | **4.47 ms** (4.20 MiB) | **6.89 ms** (4.20 MiB) | **4.58 ms** (4.69 MiB) | **34.70 ms** (47.45 MiB) | **412.71 ms** (232.08 MiB) | **37.07 ms** (41.34 MiB) |
| `11_abs_diff_bounds` | contract | **4.55 ms** (4.52 MiB) | **7.01 ms** (4.52 MiB) | **6.91 ms** (4.81 MiB) | — | **462.77 ms** (241.36 MiB) | **38.77 ms** (45.52 MiB) |
| `12_ring_poly_identity` | algebra | **4.37 ms** (4.17 MiB) | **6.81 ms** (4.17 MiB) | **4.47 ms** (4.42 MiB) | **243.07 ms** (46.16 MiB) | **432.65 ms** (235.88 MiB) | **36.44 ms** (36.98 MiB) |
| `13_bv_xor_swap` | bitvec | **4.33 ms** (3.83 MiB) | **6.75 ms** (3.83 MiB) | **4.70 ms** (4.59 MiB) | — | **460.55 ms** (233.11 MiB) | **52.06 ms** (52.25 MiB) |
| `14_binary_search_bounds` | loop | **4.76 ms** (4.64 MiB) | **7.19 ms** (4.64 MiB) | **4.87 ms** (4.72 MiB) | — | **532.45 ms** (255.11 MiB) | **43.46 ms** (49.84 MiB) |
| `15_bmc_popcount_bound` | bmc | **5.33 ms** (4.64 MiB) | **7.77 ms** (4.64 MiB) | **5.47 ms** (4.69 MiB) | **67.28 ms** (47.08 MiB) | **634.78 ms** (302.84 MiB) | **112.46 ms** (84.50 MiB) |
| `16_concrete_gcd_lcm` | concrete | **4.72 ms** (4.84 MiB) | **7.15 ms** (4.84 MiB) | **4.79 ms** (5.16 MiB) | **67.15 ms** (47.55 MiB) | **436.91 ms** (240.22 MiB) | **11.06 ms** (18.34 MiB) |
| `17_neg_overflow_midpoint` | negative | **4.49 ms** (4.31 MiB) | **6.91 ms** (4.31 MiB) | **4.57 ms** (4.72 MiB) | — | **434.75 ms** (232.20 MiB) | **37.88 ms** (41.12 MiB) |
| `18_neg_oob_index` | negative | **4.42 ms** (4.25 MiB) | **6.89 ms** (4.25 MiB) | **4.57 ms** (4.69 MiB) | **34.28 ms** (47.52 MiB) | **423.54 ms** (232.14 MiB) | **37.61 ms** (42.23 MiB) |
| `19_leap_borrow` | contract | **4.60 ms** (4.52 MiB) | **7.11 ms** (4.52 MiB) | — | — | **447.73 ms** (236.75 MiB) | **36.11 ms** (45.02 MiB) |
| `20_leap_enumeration` | concrete | **4.78 ms** (4.80 MiB) | **7.20 ms** (4.80 MiB) | — | — | **455.37 ms** (242.88 MiB) | **40.97 ms** (44.81 MiB) |
| `21_leap_trace` | concrete | **4.97 ms** (4.78 MiB) | **7.40 ms** (4.78 MiB) | — | — | **433.68 ms** (240.52 MiB) | **12.13 ms** (20.48 MiB) |
| `22_leap_probe` | kernel | — | — | — | — | **521.84 ms** (283.19 MiB) | **8.29 ms** (16.83 MiB) |
| `23_leap_tail` | kernel | — | — | — | — | **524.72 ms** (276.14 MiB) | **10.16 ms** (17.89 MiB) |
| `24_leap_probe_depth` | kernel | **4.40 ms** (3.94 MiB) | **6.78 ms** (3.94 MiB) | — | — | **542.98 ms** (259.16 MiB) | **2676.60 ms** (795.42 MiB) |
| `25_leap_same_head` | kernel | — | — | — | — | **505.93 ms** (237.78 MiB) | **37.50 ms** (38.03 MiB) |
| `26_leap_same_head_body` | kernel | — | — | — | — | **433.43 ms** (243.34 MiB) | **24.68 ms** (25.88 MiB) |
| `27_leap_same_head_stuck` | kernel | — | — | — | — | **485.47 ms** (237.39 MiB) | **40.75 ms** (36.30 MiB) |

## Geometric-Mean Ratio vs Dewdrop (`--prove-only`)

| Verifier | Geo-mean time vs Dewdrop | Cases compared |
| --- | ---: | ---: |
| Dewdrop (`dew prove`) | 1.52x | 22/27 |
| Dewdrop (Lean 4) | 1.03x | 18/27 |
| Blood (`blood check`) | 13.74x | 9/27 |
| Lean 4 | 103.05x | 22/27 |
| Leap Kernel (Lean 4) | 9.08x | 22/27 |

## Scale Benchmark: Full `self_host/` Compiler (140 files, 0 `assume`s)

- `dewdrop-dew --prove-only --prove-strict` (140 files, zero emitted bytes): **9180.15 ms** median (min 9093.38 ms, max 9254.51 ms), peak RSS **67.92 MiB**
