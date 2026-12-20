# Dewdrop Formal Verification Benchmarks

Measured on `x86_64` (linux-x86_64), `7` runs after `1` warmup (cold CLI process invocation, prove-only mode with zero codegen where supported).

## Toolchains

| Verifier | Status | Version |
| --- | --- | --- |
| Dewdrop (`--prove-only`) | measured | `dewdrop 0.5.0 (self-hosted)` |
| Dewdrop (`dew prove`) | measured | `dewdrop 0.5.0 (self-hosted)` |
| Dafny | not installed | `—` |
| Verus (Rust) | not installed | `—` |
| Kani (Rust) | not installed | `—` |
| Lean 4 | not installed | `—` |
| CBMC (C) | not installed | `—` |
| Frama-C / WP (C) | not installed | `—` |

## Verification Latency (median ms) & Peak RSS (MiB)

| Benchmark | Class | Dewdrop (`--prove-only`) | Dewdrop (`dew prove`) |
| --- | --- | ---: | ---: |
| `01_clamp_bounds` | contract | **1.24 ms** (2.41 MiB) | **1.46 ms** (2.41 MiB) |
| `02_checked_div_safety` | contract | **1.21 ms** (2.41 MiB) | **1.50 ms** (2.41 MiB) |
| `03_minmax_relational` | contract | **1.17 ms** (2.41 MiB) | **1.51 ms** (2.41 MiB) |
| `04_array_sum_loop` | loop | **1.19 ms** (2.66 MiB) | **1.39 ms** (2.66 MiB) |
| `05_find_first_loop` | loop | **1.16 ms** (2.78 MiB) | **1.67 ms** (2.78 MiB) |
| `06_gcd_termination` | loop | **1.06 ms** (2.41 MiB) | **1.53 ms** (2.41 MiB) |
| `07_bmc_ascii_disjoint` | bmc | **1.31 ms** (2.41 MiB) | **1.54 ms** (2.41 MiB) |
| `08_bmc_bitmask_cover` | bmc | **13.41 ms** (2.41 MiB) | **13.29 ms** (2.41 MiB) |
| `09_concrete_fib_proof` | concrete | **1.11 ms** (2.53 MiB) | **1.39 ms** (2.53 MiB) |
| `10_neg_bad_postcondition` | negative | **1.35 ms** (4.28 MiB) | **1.53 ms** (4.28 MiB) |

## Geometric-Mean Ratio vs Dewdrop (`--prove-only`)

| Verifier | Geo-mean time vs Dewdrop | Cases compared |
| --- | ---: | ---: |
| Dewdrop (`dew prove`) | 1.22x | 10/10 |

## Scale Benchmark: Full `self_host/` Compiler (98 files, ~189k LOC, 0 `assume`s)

- `dewdrop-dew --prove-only` (98 files, zero emitted bytes): **696.85 ms** median (min 692.89 ms, max 697.82 ms), peak RSS **18.86 MiB**
