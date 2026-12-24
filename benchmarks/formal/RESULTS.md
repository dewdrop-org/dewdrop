# Dewdrop Formal Verification Benchmarks

Measured on `x86_64` (linux-x86_64), `7` runs after `1` warmup (cold CLI process invocation, prove-only mode with zero codegen where supported).

## Toolchains

| Verifier | Status | Version |
| --- | --- | --- |
| Dewdrop (`--prove-only`) | measured | `dewdrop 0.6.0 (self-hosted)` |
| Dewdrop (`dew prove`) | measured | `dewdrop 0.6.0 (self-hosted)` |
| Dafny | measured | `4.11.0+fcb2042d6d043a2634f0854338c08feeaaaf4ae2` |
| Verus (Rust) | measured | `Verus 0.2026.12.13.c2ee748` |
| Kani (Rust) | not installed | `—` |
| Lean 4 | measured | `Lean (version 4.37.1, x86_64-unknown-linux-gnu, commit 6be762c4573d467cf3159beda61a8e74cc269a36, Release)` |
| bee-lean (Lean 4) | measured | `bee-lean 1.1.0 (7dba70b)` |
| CBMC (C) | measured | `6.11.0 (cbmc-6.11.0)` |
| Frama-C / WP (C) | not installed | `—` |

## Verification Latency (median ms) & Peak RSS (MiB)

| Benchmark | Class | Dewdrop (`--prove-only`) | Dewdrop (`dew prove`) | Dafny | Verus (Rust) | Lean 4 | bee-lean (Lean 4) | CBMC (C) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `01_clamp_bounds` | contract | **1.37 ms** (3.68 MiB) | **1.85 ms** (3.68 MiB) | **667.77 ms** (96.06 MiB) | **494.22 ms** (334.13 MiB) | **143.18 ms** (326.93 MiB) | **122.61 ms** (153.36 MiB) | **31.77 ms** (22.78 MiB) |
| `02_checked_div_safety` | contract | **1.35 ms** (3.68 MiB) | **1.79 ms** (3.68 MiB) | **641.09 ms** (94.87 MiB) | **528.50 ms** (335.51 MiB) | **134.01 ms** (324.43 MiB) | **144.68 ms** (154.33 MiB) | **33.28 ms** (22.68 MiB) |
| `03_minmax_relational` | contract | **1.69 ms** (3.79 MiB) | **2.04 ms** (3.80 MiB) | **667.42 ms** (95.80 MiB) | **504.34 ms** (334.66 MiB) | **150.31 ms** (330.45 MiB) | **119.46 ms** (152.57 MiB) | **50.59 ms** (22.70 MiB) |
| `04_array_sum_loop` | loop | **1.17 ms** (3.80 MiB) | **1.75 ms** (3.80 MiB) | **672.88 ms** (99.20 MiB) | **521.91 ms** (340.84 MiB) | **158.42 ms** (333.19 MiB) | **122.86 ms** (160.11 MiB) | **34.81 ms** (22.61 MiB) |
| `05_find_first_loop` | loop | **1.32 ms** (3.80 MiB) | **1.95 ms** (3.80 MiB) | **682.49 ms** (99.88 MiB) | **525.89 ms** (340.24 MiB) | **166.14 ms** (333.78 MiB) | **160.51 ms** (174.32 MiB) | **41.53 ms** (22.73 MiB) |
| `06_gcd_termination` | loop | **1.34 ms** (3.68 MiB) | **1.71 ms** (3.68 MiB) | **669.69 ms** (95.90 MiB) | **506.48 ms** (332.38 MiB) | **123.97 ms** (325.73 MiB) | **28.45 ms** (44.73 MiB) | **165.42 ms** (32.98 MiB) |
| `07_bmc_ascii_disjoint` | bmc | **2.02 ms** (3.80 MiB) | **2.28 ms** (3.80 MiB) | **645.34 ms** (95.85 MiB) | **498.89 ms** (333.66 MiB) | **138.74 ms** (326.95 MiB) | **57.69 ms** (90.36 MiB) | **29.39 ms** (22.51 MiB) |
| `08_bmc_bitmask_cover` | bmc | **15.97 ms** (3.68 MiB) | **16.10 ms** (3.68 MiB) | **671.84 ms** (99.65 MiB) | **510.95 ms** (333.72 MiB) | **1770.50 ms** (602.83 MiB) | **272.35 ms** (253.46 MiB) | **29.78 ms** (22.50 MiB) |
| `09_concrete_fib_proof` | concrete | **1.44 ms** (3.93 MiB) | **2.01 ms** (3.93 MiB) | **723.87 ms** (100.14 MiB) | **506.44 ms** (332.42 MiB) | **135.00 ms** (326.01 MiB) | **36.23 ms** (55.46 MiB) | **33.31 ms** (22.68 MiB) |
| `10_neg_bad_postcondition` | negative | **1.71 ms** (6.55 MiB) | **1.82 ms** (6.55 MiB) | **657.04 ms** (95.66 MiB) | **496.40 ms** (336.16 MiB) | **106.37 ms** (320.59 MiB) | **129.31 ms** (160.50 MiB) | **29.12 ms** (22.71 MiB) |

## Geometric-Mean Ratio vs Dewdrop (`--prove-only`)

| Verifier | Geo-mean time vs Dewdrop | Cases compared |
| --- | ---: | ---: |
| Dewdrop (`dew prove`) | 1.26x | 10/10 |
| Dafny | 358.53x | 10/10 |
| Verus (Rust) | 272.68x | 10/10 |
| Lean 4 | 95.68x | 10/10 |
| bee-lean (Lean 4) | 52.84x | 10/10 |
| CBMC (C) | 21.49x | 10/10 |

## Scale Benchmark: Full `self_host/` Compiler (100 files, 0 `assume`s)

- `dewdrop-dew --prove-only --prove-strict` (100 files, zero emitted bytes): **3022.60 ms** median (min 2979.08 ms, max 3071.26 ms), peak RSS **33.24 MiB**
