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
| Clang C | 75 | 1.2988× | 14 |
| Rust | 75 | 1.3404× | 13 |
| Upstream Goose | 75 | 1.0318× | 29 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.97x | 1.26x | 1.30x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.93x | 1.03x | 1.44x |
| Best-Case Optimized | 36 | 1.00x | 1.01x | 1.57x | 1.16x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.08x | 1.95x | 1.43x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.07x | 1.32x | 1.58x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.05x | 1.30x | 1.56x |
| Sorting & Substring Search | 8 | 1.00x | 0.46x | 0.74x | 0.84x |
| Graph Algorithms | 6 | 1.00x | 0.70x | 0.84x | 1.11x |
| Standard Library & Data Structures | 9 | 1.00x | 1.39x | 1.41x | 1.53x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.03x | 1.70x | 1.54x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.12x | 1.40x | 1.22x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.00x | 0.90x | 0.99x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 535 ms / 48.7 KiB | 2681 ms / 1993.8 KiB | 487 ms / 94.9 KiB | 582 ms / 303.1 KiB |
| `02_int_crypto` | 479 ms / 32.6 KiB | 2185 ms / 1967.3 KiB | 521 ms / 94.7 KiB | 600 ms / 286.8 KiB |
| `03_parsing_codecs` | 432 ms / 33.0 KiB | 2286 ms / 1983.0 KiB | 728 ms / 99.0 KiB | 604 ms / 299.0 KiB |
| `04_sorting_search` | 404 ms / 41.0 KiB | 2132 ms / 1994.2 KiB | 529 ms / 91.2 KiB | 599 ms / 286.8 KiB |
| `05_graphs` | 234 ms / 33.2 KiB | 2056 ms / 1969.8 KiB | 480 ms / 90.6 KiB | 620 ms / 288.0 KiB |
| `06_stdlib_collections` | 511 ms / 41.2 KiB | 2274 ms / 2023.5 KiB | 686 ms / 99.0 KiB | 575 ms / 280.1 KiB |
| `07_numerical_linalg` | 455 ms / 49.0 KiB | 2196 ms / 1991.4 KiB | 413 ms / 86.7 KiB | 605 ms / 283.2 KiB |
| `08_codecs_hashing` | 193 ms / 24.7 KiB | 2066 ms / 1966.3 KiB | 377 ms / 86.5 KiB | 666 ms / 278.2 KiB |
| `09_dp_search` | 243 ms / 36.8 KiB | 2013 ms / 1975.4 KiB | 397 ms / 86.5 KiB | 552 ms / 280.5 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.369 ms | 1.824 ms | 2.411 ms | 3.317 ms | 2.42x | 1.82x | 1.38x |
| `nbody` | `optimized` | 2.142 ms | 2.391 ms | 2.456 ms | 4.746 ms | 2.22x | 1.98x | 1.93x |
| `mandelbrot` | `idiomatic` | 8.562 ms | 9.007 ms | 9.306 ms | 9.304 ms | 1.09x | 1.03x | 1.00x |
| `mandelbrot` | `optimized` | 620.31 us | 662.36 us | 2.160 ms | 512.08 us | 0.83x | 0.77x | 0.24x |
| `matmul` | `idiomatic` | 1.510 ms | 1.530 ms | 2.414 ms | 2.363 ms | 1.57x | 1.54x | 0.98x |
| `matmul` | `optimized` | 97.05 us | 147.76 us | 974.70 us | 206.67 us | 2.13x | 1.40x | 0.21x |
| `spectral_norm` | `idiomatic` | 6.251 ms | 4.170 ms | 8.126 ms | 6.490 ms | 1.04x | 1.56x | 0.80x |
| `spectral_norm` | `optimized` | 1.924 ms | 1.959 ms | 6.524 ms | 1.537 ms | 0.80x | 0.78x | 0.24x |
| `raytrace_spheres` | `idiomatic` | 497.90 us | 544.82 us | 630.65 us | 839.60 us | 1.69x | 1.54x | 1.33x |
| `raytrace_spheres` | `optimized` | 376.59 us | 440.72 us | 442.91 us | 585.48 us | 1.55x | 1.33x | 1.32x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 681.86 us | 1.088 ms | 1.035 ms | 1.561 ms | 2.29x | 1.44x | 1.51x |
| `sieve` | `optimized` | 469.21 us | 477.01 us | 533.46 us | 542.11 us | 1.16x | 1.14x | 1.02x |
| `sha256` | `idiomatic` | 676.41 us | 752.63 us | 670.18 us | 1.175 ms | 1.74x | 1.56x | 1.75x |
| `sha256` | `optimized` | 634.06 us | 651.95 us | 661.07 us | 949.85 us | 1.50x | 1.46x | 1.44x |
| `chacha20` | `idiomatic` | 1.228 ms | 1.290 ms | 1.496 ms | 2.452 ms | 2.00x | 1.90x | 1.64x |
| `chacha20` | `optimized` | 185.55 us | 184.79 us | 524.93 us | 357.44 us | 1.93x | 1.93x | 0.68x |
| `fft` | `idiomatic` | 126.04 us | 138.16 us | 145.94 us | 185.56 us | 1.47x | 1.34x | 1.27x |
| `fft` | `optimized` | 93.23 us | 72.67 us | 121.41 us | 93.98 us | 1.01x | 1.29x | 0.77x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 114.00 us | 62.20 us | 70.02 us | 131.84 us | 1.16x | 2.12x | 1.88x |
| `json_parse` | `optimized` | 58.48 us | 59.27 us | 100.58 us | 80.30 us | 1.37x | 1.35x | 0.80x |
| `csv_parse` | `idiomatic` | 404.82 us | 593.28 us | 406.11 us | 688.20 us | 1.70x | 1.16x | 1.69x |
| `csv_parse` | `optimized` | 268.51 us | 286.78 us | 492.73 us | 425.85 us | 1.59x | 1.48x | 0.86x |
| `base64` | `idiomatic` | 217.75 us | 263.77 us | 272.23 us | 423.68 us | 1.95x | 1.61x | 1.56x |
| `base64` | `optimized` | 205.38 us | 209.93 us | 398.58 us | 241.18 us | 1.17x | 1.15x | 0.61x |
| `lz_compress` | `idiomatic` | 194.69 us | 252.67 us | 271.03 us | 325.33 us | 1.67x | 1.29x | 1.20x |
| `lz_compress` | `optimized` | 181.11 us | 180.94 us | 278.91 us | 211.98 us | 1.17x | 1.17x | 0.76x |
| `expr_eval` | `idiomatic` | 267.99 us | 240.39 us | 333.58 us | 669.87 us | 2.50x | 2.79x | 2.01x |
| `expr_eval` | `optimized` | 251.85 us | 320.62 us | 272.87 us | 440.89 us | 1.75x | 1.38x | 1.62x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.606 ms | 944.70 us | 1.378 ms | 2.528 ms | 0.33x | 2.68x | 1.83x |
| `sort_u64` | `optimized` | 644.46 us | 668.50 us | 786.04 us | 890.82 us | 1.38x | 1.33x | 1.13x |
| `sort_u32` | `idiomatic` | 7.462 ms | 932.51 us | 1.381 ms | 2.470 ms | 0.33x | 2.65x | 1.79x |
| `sort_u32` | `optimized` | 286.33 us | 305.68 us | 387.66 us | 442.59 us | 1.55x | 1.45x | 1.14x |
| `binary_search` | `idiomatic` | 6.424 ms | 2.042 ms | 6.829 ms | 7.479 ms | 1.16x | 3.66x | 1.10x |
| `binary_search` | `optimized` | 6.306 ms | 2.037 ms | 2.107 ms | 1.690 ms | 0.27x | 0.83x | 0.80x |
| `string_search` | `idiomatic` | 2.676 ms | 3.122 ms | 2.386 ms | 4.593 ms | 1.72x | 1.47x | 1.92x |
| `string_search` | `optimized` | 384.96 us | 403.41 us | 1.923 ms | 766.35 us | 1.99x | 1.90x | 0.40x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 906.21 us | 729.28 us | 689.01 us | 1.111 ms | 1.23x | 1.52x | 1.61x |
| `dijkstra` | `optimized` | 346.77 us | 348.07 us | 386.42 us | 142.67 us | 0.41x | 0.41x | 0.37x |
| `kruskal_mst` | `idiomatic` | 4.379 ms | 666.38 us | 948.43 us | 2.194 ms | 0.50x | 3.29x | 2.31x |
| `kruskal_mst` | `optimized` | 183.10 us | 205.51 us | 217.34 us | 314.06 us | 1.72x | 1.53x | 1.45x |
| `graph_scc_bfs` | `idiomatic` | 276.45 us | 343.91 us | 429.92 us | 761.73 us | 2.76x | 2.21x | 1.77x |
| `graph_scc_bfs` | `optimized` | 379.23 us | 261.51 us | 395.84 us | 599.49 us | 1.58x | 2.29x | 1.51x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.746 ms | 4.715 ms | 2.258 ms | 3.896 ms | 1.42x | 0.83x | 1.72x |
| `hashmap_u64` | `optimized` | 964.22 us | 1.122 ms | 1.084 ms | 1.308 ms | 1.36x | 1.17x | 1.21x |
| `hashmap_str` | `idiomatic` | 317.02 us | 1.261 ms | 327.31 us | 1.204 ms | 3.80x | 0.95x | 3.68x |
| `hashmap_str` | `optimized` | 121.09 us | 121.52 us | 233.22 us | 93.34 us | 0.77x | 0.77x | 0.40x |
| `btree_ordered` | `stdlib` | 3.862 ms | 3.627 ms | 4.091 ms | 4.975 ms | 1.29x | 1.37x | 1.22x |
| `bitset_ops` | `idiomatic` | 872.74 us | 970.78 us | 4.386 ms | 1.657 ms | 1.90x | 1.71x | 0.38x |
| `bitset_ops` | `optimized` | 162.90 us | 180.49 us | 398.34 us | 236.76 us | 1.45x | 1.31x | 0.59x |
| `lru_cache` | `stdlib` | 614.87 us | 1.984 ms | 908.87 us | 1.843 ms | 3.00x | 0.93x | 2.03x |
| `fenwick_tree` | `stdlib` | 3.624 ms | 2.365 ms | 2.307 ms | 2.776 ms | 0.77x | 1.17x | 1.20x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 107.93 us | 101.96 us | 206.28 us | 153.32 us | 1.42x | 1.50x | 0.74x |
| `lu_solve` | `optimized` | 83.81 us | 79.43 us | 189.84 us | 149.51 us | 1.78x | 1.88x | 0.79x |
| `conv2d_blur` | `idiomatic` | 255.32 us | 258.17 us | 592.97 us | 316.90 us | 1.24x | 1.23x | 0.53x |
| `conv2d_blur` | `optimized` | 103.95 us | 109.86 us | 193.97 us | 155.48 us | 1.50x | 1.42x | 0.80x |
| `prefix_hist` | `idiomatic` | 119.74 us | 181.76 us | 134.87 us | 286.25 us | 2.39x | 1.57x | 2.12x |
| `prefix_hist` | `optimized` | 83.84 us | 89.60 us | 89.50 us | 159.33 us | 1.90x | 1.78x | 1.78x |
| `monte_carlo_pi` | `idiomatic` | 3.536 ms | 2.682 ms | 3.835 ms | 4.136 ms | 1.17x | 1.54x | 1.08x |
| `monte_carlo_pi` | `optimized` | 849.30 us | 921.38 us | 2.381 ms | 1.059 ms | 1.25x | 1.15x | 0.44x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.686 ms | 1.689 ms | 1.694 ms | 1.740 ms | 1.03x | 1.03x | 1.03x |
| `crc32` | `optimized` | 546.05 us | 557.31 us | 585.82 us | 345.74 us | 0.63x | 0.62x | 0.59x |
| `xxhash64` | `idiomatic` | 139.01 us | 226.76 us | 351.16 us | 316.98 us | 2.28x | 1.40x | 0.90x |
| `xxhash64` | `optimized` | 41.74 us | 41.73 us | 182.75 us | 59.92 us | 1.44x | 1.44x | 0.33x |
| `varint_codec` | `idiomatic` | 1.053 ms | 1.235 ms | 1.254 ms | 1.612 ms | 1.53x | 1.30x | 1.29x |
| `varint_codec` | `optimized` | 738.67 us | 725.93 us | 745.63 us | 980.28 us | 1.33x | 1.35x | 1.31x |
| `utf8_count` | `idiomatic` | 157.83 us | 185.06 us | 127.88 us | 291.51 us | 1.85x | 1.58x | 2.28x |
| `utf8_count` | `optimized` | 56.14 us | 63.69 us | 71.79 us | 33.28 us | 0.59x | 0.52x | 0.46x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 281.88 us | 292.79 us | 236.38 us | 475.64 us | 1.69x | 1.62x | 2.01x |
| `knapsack_dp` | `optimized` | 186.75 us | 186.27 us | 179.32 us | 70.97 us | 0.38x | 0.38x | 0.40x |
| `edit_distance` | `idiomatic` | 529.15 us | 626.95 us | 284.37 us | 422.99 us | 0.80x | 0.67x | 1.49x |
| `edit_distance` | `optimized` | 11.71 us | 12.39 us | 12.21 us | 14.40 us | 1.23x | 1.16x | 1.18x |
| `nqueens_bt` | `idiomatic` | 26.223 ms | 27.841 ms | 26.084 ms | 42.908 ms | 1.64x | 1.54x | 1.65x |
| `nqueens_bt` | `optimized` | 4.086 ms | 4.208 ms | 3.858 ms | 2.524 ms | 0.62x | 0.60x | 0.65x |
| `astar_grid` | `idiomatic` | 1.515 ms | 1.080 ms | 1.456 ms | 1.952 ms | 1.29x | 1.81x | 1.34x |
| `astar_grid` | `optimized` | 866.32 us | 841.75 us | 925.39 us | 936.67 us | 1.08x | 1.11x | 1.01x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
