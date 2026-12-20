# Dewdrop Formal Verification Benchmarks

Measured on `x86_64` (linux-x86_64), `3` runs after `1` warmup (cold CLI process invocation, prove-only mode with zero codegen where supported).

## Toolchains

| Verifier | Status | Version |
| --- | --- | --- |
| Dewdrop (`--prove-only`) | measured | `dewdrop 0.5.0 (self-hosted)` |
| Dewdrop (`dew prove`) | measured | `dewdrop 0.5.0 (self-hosted)` |
| Dafny | measured | `4.11.0+fcb2042d6d043a2634f0854338c08feeaaaf4ae2` |
| Verus (Rust) | measured | `Verus 0.2026.12.13.c2ee748` |
| Kani (Rust) | not installed | `—` |
| Lean 4 | measured | `Lean (version 4.37.1, x86_64-unknown-linux-gnu, commit 6be762c4573d467cf3159beda61a8e74cc269a36, Release)` |
| CBMC (C) | measured | `6.11.0 (cbmc-6.11.0)` |
| Frama-C / WP (C) | not installed | `—` |

## Verification Latency (median ms) & Peak RSS (MiB)

| Benchmark | Class | Dewdrop (`--prove-only`) | Dewdrop (`dew prove`) | Dafny | Verus (Rust) | Lean 4 | CBMC (C) |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `01_clamp_bounds` | contract | **1.14 ms** (2.41 MiB) | **1.56 ms** (2.41 MiB) | **667.77 ms** (96.06 MiB) | **494.22 ms** (334.13 MiB) | **139.46 ms** (323.11 MiB) | **31.77 ms** (22.78 MiB) |
| `02_checked_div_safety` | contract | **1.20 ms** (2.53 MiB) | **1.47 ms** (2.53 MiB) | **641.09 ms** (94.87 MiB) | **528.50 ms** (335.51 MiB) | **129.39 ms** (329.45 MiB) | **33.28 ms** (22.68 MiB) |
| `03_minmax_relational` | contract | **1.15 ms** (2.41 MiB) | **1.60 ms** (2.41 MiB) | **667.42 ms** (95.80 MiB) | **504.34 ms** (334.66 MiB) | **129.97 ms** (333.95 MiB) | **50.59 ms** (22.70 MiB) |
| `04_array_sum_loop` | loop | **1.22 ms** (2.78 MiB) | **1.68 ms** (2.78 MiB) | **672.88 ms** (99.20 MiB) | **521.91 ms** (340.84 MiB) | **145.75 ms** (334.89 MiB) | **34.81 ms** (22.61 MiB) |
| `05_find_first_loop` | loop | **1.17 ms** (2.78 MiB) | **1.73 ms** (2.78 MiB) | **682.49 ms** (99.88 MiB) | **525.89 ms** (340.24 MiB) | **148.99 ms** (337.52 MiB) | **41.53 ms** (22.73 MiB) |
| `06_gcd_termination` | loop | **1.14 ms** (2.41 MiB) | **1.58 ms** (2.41 MiB) | **669.69 ms** (95.90 MiB) | **506.48 ms** (332.38 MiB) | **117.51 ms** (329.39 MiB) | **165.42 ms** (32.98 MiB) |
| `07_bmc_ascii_disjoint` | bmc | **1.48 ms** (2.41 MiB) | **1.85 ms** (2.41 MiB) | **645.34 ms** (95.85 MiB) | **498.89 ms** (333.66 MiB) | **126.67 ms** (330.74 MiB) | **29.39 ms** (22.51 MiB) |
| `08_bmc_bitmask_cover` | bmc | **13.21 ms** (2.41 MiB) | **13.25 ms** (2.41 MiB) | **671.84 ms** (99.65 MiB) | **510.95 ms** (333.72 MiB) | **1982.78 ms** (601.46 MiB) | **29.78 ms** (22.50 MiB) |
| `09_concrete_fib_proof` | concrete | **1.25 ms** (2.53 MiB) | **1.49 ms** (2.53 MiB) | **723.87 ms** (100.14 MiB) | **506.44 ms** (332.42 MiB) | **117.96 ms** (327.54 MiB) | **33.31 ms** (22.68 MiB) |
| `10_neg_bad_postcondition` | negative | **1.34 ms** (4.28 MiB) | **1.64 ms** (4.28 MiB) | **657.04 ms** (95.66 MiB) | **496.40 ms** (336.16 MiB) | **101.63 ms** (324.03 MiB) | **29.12 ms** (22.71 MiB) |

## Geometric-Mean Ratio vs Dewdrop (`--prove-only`)

| Verifier | Geo-mean time vs Dewdrop | Cases compared |
| --- | ---: | ---: |
| Dewdrop (`dew prove`) | 1.28x | 10/10 |
| Dafny | 430.31x | 10/10 |
| Verus (Rust) | 327.28x | 10/10 |
| Lean 4 | 108.03x | 10/10 |
| CBMC (C) | 25.80x | 10/10 |

## Scale Benchmark: Full `self_host/` Compiler (98 files, ~189k LOC, 0 `assume`s)

- `dewdrop-dew --prove-only` (98 files, zero emitted bytes): **696.03 ms** median (min 694.80 ms, max 696.56 ms), peak RSS **18.54 MiB**
