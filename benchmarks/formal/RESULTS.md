# Dewdrop Formal Verification Benchmarks

Measured on `x86_64` (linux-x86_64), `7` runs after `1` warmup (cold CLI process invocation, prove-only mode with zero codegen where supported).

## Toolchains

| Verifier | Status | Version |
| --- | --- | --- |
| Dewdrop (`--prove-only`) | measured | `dewdrop 0.6.0 (self-hosted)` |
| Dewdrop (`dew prove`) | measured | `dewdrop 0.6.0 (self-hosted)` |
| CleverLang (`clever prove`) | measured | `clever 0.4.2 (build cleverlang 356a17f5+dirty, cleverc e725e96, 2026-12-22, std sha256:c7bdb6858a293dea4dbb8ee20e30bd30110873a8e0b319bfce8592a119b0d56e)` |
| Dafny | measured | `4.11.0+fcb2042d6d043a2634f0854338c08feeaaaf4ae2` |
| Verus (Rust) | measured | `Verus 0.2026.12.13.c2ee748` |
| Kani (Rust) | not installed | `—` |
| Lean 4 | measured | `Lean (version 4.37.1, x86_64-unknown-linux-gnu, commit 6be762c4573d467cf3159beda61a8e74cc269a36, Release)` |
| slean (Lean 4) | measured | `slean 1.12.0 (Lean 4.37.0)` |
| bee-lean (Lean 4) | measured | `bee-lean 1.1.0 (7dba70b)` |
| CBMC (C) | measured | `6.11.0 (cbmc-6.11.0)` |
| Frama-C / WP (C) | not installed | `—` |

## Verification Latency (median ms) & Peak RSS (MiB)

| Benchmark | Class | Dewdrop (`--prove-only`) | Dewdrop (`dew prove`) | CleverLang (`clever prove`) | Dafny | Verus (Rust) | Lean 4 | slean (Lean 4) | bee-lean (Lean 4) | CBMC (C) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `01_clamp_bounds` | contract | **1.61 ms** (3.55 MiB) | **2.17 ms** (3.77 MiB) | **58.51 ms** (53.14 MiB) | **667.77 ms** (96.06 MiB) | **494.22 ms** (334.13 MiB) | **164.54 ms** (327.05 MiB) | **195.96 ms** (671.58 MiB) | **125.96 ms** (153.27 MiB) | **31.77 ms** (22.78 MiB) |
| `02_checked_div_safety` | contract | **1.40 ms** (3.59 MiB) | **1.88 ms** (3.75 MiB) | **128.85 ms** (81.16 MiB) | **641.09 ms** (94.87 MiB) | **528.50 ms** (335.51 MiB) | **135.64 ms** (324.46 MiB) | **204.10 ms** (673.92 MiB) | **125.75 ms** (154.43 MiB) | **33.28 ms** (22.68 MiB) |
| `03_minmax_relational` | contract | **1.71 ms** (3.73 MiB) | **2.23 ms** (3.93 MiB) | **61.98 ms** (57.27 MiB) | **667.42 ms** (95.80 MiB) | **504.34 ms** (334.66 MiB) | **145.59 ms** (330.57 MiB) | **203.16 ms** (672.95 MiB) | **119.76 ms** (152.53 MiB) | **50.59 ms** (22.70 MiB) |
| `04_array_sum_loop` | loop | **1.38 ms** (3.75 MiB) | **1.75 ms** (3.86 MiB) | **399.85 ms** (81.99 MiB) | **672.88 ms** (99.20 MiB) | **521.91 ms** (340.84 MiB) | **186.71 ms** (333.35 MiB) | **235.20 ms** (672.60 MiB) | **152.17 ms** (160.05 MiB) | **34.81 ms** (22.61 MiB) |
| `05_find_first_loop` | loop | **1.50 ms** (3.75 MiB) | **1.93 ms** (3.86 MiB) | **470.25 ms** (80.47 MiB) | **682.49 ms** (99.88 MiB) | **525.89 ms** (340.24 MiB) | **162.30 ms** (333.90 MiB) | **231.62 ms** (673.85 MiB) | **151.35 ms** (174.50 MiB) | **41.53 ms** (22.73 MiB) |
| `06_gcd_termination` | loop | **1.32 ms** (3.55 MiB) | **1.84 ms** (3.62 MiB) | **2140.23 ms** (2753.32 MiB) | **669.69 ms** (95.90 MiB) | **506.48 ms** (332.38 MiB) | **123.61 ms** (325.70 MiB) | **202.12 ms** (674.04 MiB) | **33.67 ms** (44.79 MiB) | **165.42 ms** (32.98 MiB) |
| `07_bmc_ascii_disjoint` | bmc | **2.11 ms** (4.02 MiB) | **2.54 ms** (4.11 MiB) | **34.77 ms** (45.24 MiB) | **645.34 ms** (95.85 MiB) | **498.89 ms** (333.66 MiB) | **146.80 ms** (327.25 MiB) | **193.51 ms** (672.08 MiB) | **70.02 ms** (90.41 MiB) | **29.39 ms** (22.51 MiB) |
| `08_bmc_bitmask_cover` | bmc | **18.10 ms** (3.80 MiB) | **18.48 ms** (3.87 MiB) | **38.15 ms** (45.54 MiB) | **671.84 ms** (99.65 MiB) | **510.95 ms** (333.72 MiB) | **1854.57 ms** (602.91 MiB) | **1074.57 ms** (946.60 MiB) | **284.78 ms** (253.46 MiB) | **29.78 ms** (22.50 MiB) |
| `09_concrete_fib_proof` | concrete | **1.63 ms** (4.01 MiB) | **2.30 ms** (4.07 MiB) | **149.34 ms** (56.59 MiB) | **723.87 ms** (100.14 MiB) | **506.44 ms** (332.42 MiB) | **125.02 ms** (324.13 MiB) | **187.31 ms** (671.47 MiB) | **37.74 ms** (55.44 MiB) | **33.31 ms** (22.68 MiB) |
| `10_neg_bad_postcondition` | negative | **1.77 ms** (6.52 MiB) | **2.46 ms** (6.52 MiB) | **33.13 ms** (45.13 MiB) | **657.04 ms** (95.66 MiB) | **496.40 ms** (336.16 MiB) | **120.08 ms** (320.53 MiB) | **185.59 ms** (673.67 MiB) | **140.16 ms** (160.45 MiB) | **29.12 ms** (22.71 MiB) |

## Geometric-Mean Ratio vs Dewdrop (`--prove-only`)

| Verifier | Geo-mean time vs Dewdrop | Cases compared |
| --- | ---: | ---: |
| Dewdrop (`dew prove`) | 1.29x | 10/10 |
| CleverLang (`clever prove`) | 63.53x | 10/10 |
| Dafny | 330.89x | 10/10 |
| Verus (Rust) | 251.66x | 10/10 |
| Lean 4 | 91.95x | 10/10 |
| slean (Lean 4) | 118.83x | 10/10 |
| bee-lean (Lean 4) | 51.64x | 10/10 |
| CBMC (C) | 19.84x | 10/10 |

## Scale Benchmark: Full `self_host/` Compiler (115 files, 0 `assume`s)

- `dewdrop-dew --prove-only --prove-strict` (115 files, zero emitted bytes): **3716.21 ms** median (min 3705.38 ms, max 3786.26 ms), peak RSS **37.30 MiB**
