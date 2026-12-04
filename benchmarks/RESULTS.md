# Dewdrop vs C vs Rust vs Goose — Comprehensive Benchmark Results

## Environment & Compiler Configuration

- **CPU**: `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics`
- **C**: `clang version 23.1.3` (`-O3 -march=native -lm`)
- **Rust**: `rustc 1.99.0 (b940084d7 2026-09-28)` (`-C opt-level=3 -C target-cpu=native -C lto=fat -C codegen-units=1`)
- **Goose**: `goose v2026.4 (runtime dce889723a23)` (`goose build -O2`, upstream release)
- **Dewdrop**: Self-hosted `build/dewdrop-dew -Dtarget=x86_64-v3` (direct-to-SSA ELF64, static zero-libc Linux binary)

All benchmark processes ran on logical CPU 4. The starting language rotated by one position per suite.

## Dew runtime against each competitor

Ratios use per-call medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 75 | 1.2725× | 16 |
| Rust | 75 | 1.3283× | 14 |
| Upstream Goose | 75 | 1.0388× | 30 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.96x | 1.23x | 1.27x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.93x | 1.00x | 1.43x |
| Best-Case Optimized | 36 | 1.00x | 0.99x | 1.52x | 1.12x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 1.64x | 1.25x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.02x | 1.36x | 1.58x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 0.99x | 1.26x | 1.53x |
| Sorting & Substring Search | 8 | 1.00x | 0.47x | 0.76x | 0.86x |
| Graph Algorithms | 6 | 1.00x | 0.70x | 0.86x | 1.12x |
| Standard Library & Data Structures | 9 | 1.00x | 1.42x | 1.35x | 1.53x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.01x | 1.67x | 1.52x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.13x | 1.39x | 1.21x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.01x | 0.90x | 0.98x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 436 ms / 48.7 KiB | 2013 ms / 1993.8 KiB | 483 ms / 94.9 KiB | 556 ms / 303.1 KiB |
| `02_int_crypto` | 462 ms / 32.6 KiB | 1879 ms / 1967.3 KiB | 479 ms / 94.7 KiB | 593 ms / 286.8 KiB |
| `03_parsing_codecs` | 412 ms / 33.0 KiB | 2094 ms / 1983.0 KiB | 675 ms / 99.0 KiB | 553 ms / 299.0 KiB |
| `04_sorting_search` | 395 ms / 41.0 KiB | 1991 ms / 1994.2 KiB | 488 ms / 91.2 KiB | 548 ms / 286.8 KiB |
| `05_graphs` | 213 ms / 33.2 KiB | 1767 ms / 1969.8 KiB | 425 ms / 90.6 KiB | 549 ms / 287.8 KiB |
| `06_stdlib_collections` | 454 ms / 41.2 KiB | 2170 ms / 2023.5 KiB | 645 ms / 99.0 KiB | 539 ms / 280.1 KiB |
| `07_numerical_linalg` | 439 ms / 49.0 KiB | 1966 ms / 1991.4 KiB | 394 ms / 86.7 KiB | 548 ms / 283.2 KiB |
| `08_codecs_hashing` | 190 ms / 24.7 KiB | 1802 ms / 1966.3 KiB | 324 ms / 86.5 KiB | 554 ms / 278.2 KiB |
| `09_dp_search` | 236 ms / 36.8 KiB | 1859 ms / 1975.4 KiB | 374 ms / 86.5 KiB | 550 ms / 280.5 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.389 ms | 1.766 ms | 2.320 ms | 3.178 ms | 2.29x | 1.80x | 1.37x |
| `nbody` | `optimized` | 2.056 ms | 2.187 ms | 2.364 ms | 3.402 ms | 1.65x | 1.56x | 1.44x |
| `mandelbrot` | `idiomatic` | 8.355 ms | 8.577 ms | 8.665 ms | 8.250 ms | 0.99x | 0.96x | 0.95x |
| `mandelbrot` | `optimized` | 589.85 us | 640.17 us | 1.367 ms | 388.74 us | 0.66x | 0.61x | 0.28x |
| `matmul` | `idiomatic` | 1.444 ms | 1.498 ms | 1.481 ms | 1.810 ms | 1.25x | 1.21x | 1.22x |
| `matmul` | `optimized` | 96.20 us | 144.79 us | 540.38 us | 122.15 us | 1.27x | 0.84x | 0.23x |
| `spectral_norm` | `idiomatic` | 5.984 ms | 3.973 ms | 6.555 ms | 6.493 ms | 1.08x | 1.63x | 0.99x |
| `spectral_norm` | `optimized` | 1.915 ms | 1.889 ms | 6.265 ms | 1.488 ms | 0.78x | 0.79x | 0.24x |
| `raytrace_spheres` | `idiomatic` | 476.28 us | 516.25 us | 607.24 us | 822.54 us | 1.73x | 1.59x | 1.35x |
| `raytrace_spheres` | `optimized` | 363.61 us | 418.22 us | 426.69 us | 578.67 us | 1.59x | 1.38x | 1.36x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 651.52 us | 685.82 us | 1.032 ms | 1.524 ms | 2.34x | 2.22x | 1.48x |
| `sieve` | `optimized` | 463.35 us | 471.69 us | 525.46 us | 522.40 us | 1.13x | 1.11x | 0.99x |
| `sha256` | `idiomatic` | 637.64 us | 750.42 us | 670.95 us | 1.156 ms | 1.81x | 1.54x | 1.72x |
| `sha256` | `optimized` | 632.02 us | 648.91 us | 658.68 us | 936.07 us | 1.48x | 1.44x | 1.42x |
| `chacha20` | `idiomatic` | 1.222 ms | 1.290 ms | 1.550 ms | 2.378 ms | 1.95x | 1.84x | 1.53x |
| `chacha20` | `optimized` | 184.64 us | 184.64 us | 536.21 us | 355.58 us | 1.93x | 1.93x | 0.66x |
| `fft` | `idiomatic` | 122.75 us | 132.84 us | 144.06 us | 177.14 us | 1.44x | 1.33x | 1.23x |
| `fft` | `optimized` | 88.30 us | 68.20 us | 119.30 us | 87.81 us | 0.99x | 1.29x | 0.74x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 114.66 us | 59.05 us | 69.75 us | 130.44 us | 1.14x | 2.21x | 1.87x |
| `json_parse` | `optimized` | 59.20 us | 56.18 us | 100.19 us | 79.54 us | 1.34x | 1.42x | 0.79x |
| `csv_parse` | `idiomatic` | 438.32 us | 560.04 us | 395.29 us | 686.42 us | 1.57x | 1.23x | 1.74x |
| `csv_parse` | `optimized` | 280.13 us | 274.01 us | 486.26 us | 411.86 us | 1.47x | 1.50x | 0.85x |
| `base64` | `idiomatic` | 226.02 us | 252.61 us | 263.81 us | 420.55 us | 1.86x | 1.66x | 1.59x |
| `base64` | `optimized` | 201.55 us | 201.20 us | 383.63 us | 232.80 us | 1.16x | 1.16x | 0.61x |
| `lz_compress` | `idiomatic` | 187.40 us | 245.77 us | 265.35 us | 328.61 us | 1.75x | 1.34x | 1.24x |
| `lz_compress` | `optimized` | 177.32 us | 172.26 us | 271.16 us | 211.09 us | 1.19x | 1.23x | 0.78x |
| `expr_eval` | `idiomatic` | 263.99 us | 234.22 us | 327.11 us | 669.38 us | 2.54x | 2.86x | 2.05x |
| `expr_eval` | `optimized` | 250.47 us | 307.29 us | 269.62 us | 438.66 us | 1.75x | 1.43x | 1.63x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.409 ms | 943.75 us | 1.386 ms | 2.495 ms | 0.34x | 2.64x | 1.80x |
| `sort_u64` | `optimized` | 617.65 us | 644.82 us | 788.53 us | 894.25 us | 1.45x | 1.39x | 1.13x |
| `sort_u32` | `idiomatic` | 7.219 ms | 923.63 us | 1.346 ms | 2.464 ms | 0.34x | 2.67x | 1.83x |
| `sort_u32` | `optimized` | 292.47 us | 299.01 us | 355.04 us | 444.91 us | 1.52x | 1.49x | 1.25x |
| `binary_search` | `idiomatic` | 5.973 ms | 1.999 ms | 6.701 ms | 7.431 ms | 1.24x | 3.72x | 1.11x |
| `binary_search` | `optimized` | 5.983 ms | 1.996 ms | 2.070 ms | 1.669 ms | 0.28x | 0.84x | 0.81x |
| `string_search` | `idiomatic` | 2.642 ms | 3.065 ms | 2.601 ms | 4.565 ms | 1.73x | 1.49x | 1.76x |
| `string_search` | `optimized` | 384.27 us | 396.90 us | 2.023 ms | 739.70 us | 1.92x | 1.86x | 0.37x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 926.86 us | 710.57 us | 679.70 us | 1.122 ms | 1.21x | 1.58x | 1.65x |
| `dijkstra` | `optimized` | 351.32 us | 348.25 us | 395.69 us | 143.05 us | 0.41x | 0.41x | 0.36x |
| `kruskal_mst` | `idiomatic` | 4.502 ms | 662.73 us | 971.93 us | 2.196 ms | 0.49x | 3.31x | 2.26x |
| `kruskal_mst` | `optimized` | 178.41 us | 207.44 us | 222.91 us | 325.34 us | 1.82x | 1.57x | 1.46x |
| `graph_scc_bfs` | `idiomatic` | 271.35 us | 348.18 us | 441.05 us | 770.71 us | 2.84x | 2.21x | 1.75x |
| `graph_scc_bfs` | `optimized` | 365.84 us | 254.28 us | 401.94 us | 578.81 us | 1.58x | 2.28x | 1.44x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.855 ms | 8.395 ms | 2.192 ms | 3.915 ms | 1.37x | 0.47x | 1.79x |
| `hashmap_u64` | `optimized` | 996.68 us | 1.092 ms | 1.051 ms | 1.335 ms | 1.34x | 1.22x | 1.27x |
| `hashmap_str` | `idiomatic` | 321.12 us | 1.288 ms | 305.71 us | 1.167 ms | 3.63x | 0.91x | 3.82x |
| `hashmap_str` | `optimized` | 124.97 us | 129.69 us | 240.67 us | 93.66 us | 0.75x | 0.72x | 0.39x |
| `btree_ordered` | `stdlib` | 3.994 ms | 3.531 ms | 3.952 ms | 5.368 ms | 1.34x | 1.52x | 1.36x |
| `bitset_ops` | `idiomatic` | 899.75 us | 922.10 us | 4.190 ms | 1.722 ms | 1.91x | 1.87x | 0.41x |
| `bitset_ops` | `optimized` | 166.55 us | 169.19 us | 389.81 us | 236.37 us | 1.42x | 1.40x | 0.61x |
| `lru_cache` | `stdlib` | 619.96 us | 1.824 ms | 900.72 us | 1.951 ms | 3.15x | 1.07x | 2.17x |
| `fenwick_tree` | `stdlib` | 3.650 ms | 2.292 ms | 2.385 ms | 2.874 ms | 0.79x | 1.25x | 1.20x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 110.43 us | 103.30 us | 207.86 us | 154.34 us | 1.40x | 1.49x | 0.74x |
| `lu_solve` | `optimized` | 85.71 us | 79.31 us | 190.95 us | 150.48 us | 1.76x | 1.90x | 0.79x |
| `conv2d_blur` | `idiomatic` | 264.87 us | 265.11 us | 585.56 us | 324.28 us | 1.22x | 1.22x | 0.55x |
| `conv2d_blur` | `optimized` | 105.66 us | 106.18 us | 196.47 us | 155.28 us | 1.47x | 1.46x | 0.79x |
| `prefix_hist` | `idiomatic` | 119.53 us | 178.65 us | 137.26 us | 286.12 us | 2.39x | 1.60x | 2.08x |
| `prefix_hist` | `optimized` | 85.06 us | 88.30 us | 89.70 us | 161.54 us | 1.90x | 1.83x | 1.80x |
| `monte_carlo_pi` | `idiomatic` | 3.668 ms | 2.731 ms | 3.933 ms | 4.272 ms | 1.16x | 1.56x | 1.09x |
| `monte_carlo_pi` | `optimized` | 882.00 us | 942.33 us | 2.433 ms | 1.095 ms | 1.24x | 1.16x | 0.45x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.760 ms | 1.771 ms | 1.771 ms | 1.796 ms | 1.02x | 1.01x | 1.01x |
| `crc32` | `optimized` | 566.01 us | 585.12 us | 603.28 us | 353.03 us | 0.62x | 0.60x | 0.59x |
| `xxhash64` | `idiomatic` | 142.05 us | 232.61 us | 355.96 us | 324.46 us | 2.28x | 1.39x | 0.91x |
| `xxhash64` | `optimized` | 43.52 us | 43.68 us | 187.98 us | 61.53 us | 1.41x | 1.41x | 0.33x |
| `varint_codec` | `idiomatic` | 1.088 ms | 1.276 ms | 1.291 ms | 1.653 ms | 1.52x | 1.30x | 1.28x |
| `varint_codec` | `optimized` | 757.89 us | 750.98 us | 749.93 us | 1.009 ms | 1.33x | 1.34x | 1.35x |
| `utf8_count` | `idiomatic` | 162.26 us | 193.78 us | 129.49 us | 301.00 us | 1.86x | 1.55x | 2.32x |
| `utf8_count` | `optimized` | 57.96 us | 65.80 us | 72.68 us | 34.34 us | 0.59x | 0.52x | 0.47x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 283.44 us | 297.26 us | 235.44 us | 482.75 us | 1.70x | 1.62x | 2.05x |
| `knapsack_dp` | `optimized` | 186.95 us | 187.01 us | 180.48 us | 70.37 us | 0.38x | 0.38x | 0.39x |
| `edit_distance` | `idiomatic` | 531.03 us | 629.87 us | 282.65 us | 428.18 us | 0.81x | 0.68x | 1.51x |
| `edit_distance` | `optimized` | 11.55 us | 12.58 us | 12.20 us | 14.42 us | 1.25x | 1.15x | 1.18x |
| `nqueens_bt` | `idiomatic` | 26.041 ms | 28.451 ms | 26.309 ms | 42.103 ms | 1.62x | 1.48x | 1.60x |
| `nqueens_bt` | `optimized` | 4.093 ms | 4.244 ms | 3.894 ms | 2.503 ms | 0.61x | 0.59x | 0.64x |
| `astar_grid` | `idiomatic` | 1.523 ms | 1.084 ms | 1.417 ms | 1.909 ms | 1.25x | 1.76x | 1.35x |
| `astar_grid` | `optimized` | 877.82 us | 869.53 us | 944.26 us | 925.26 us | 1.05x | 1.06x | 0.98x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
