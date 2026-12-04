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
| Clang C | 75 | 1.2747× | 15 |
| Rust | 75 | 1.3446× | 15 |
| Upstream Goose | 75 | 1.0475× | 30 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.95x | 1.22x | 1.27x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.91x | 0.99x | 1.43x |
| Best-Case Optimized | 36 | 1.00x | 0.99x | 1.51x | 1.13x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 1.63x | 1.20x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.00x | 1.33x | 1.58x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.02x | 1.26x | 1.63x |
| Sorting & Substring Search | 8 | 1.00x | 0.45x | 0.72x | 0.87x |
| Graph Algorithms | 6 | 1.00x | 0.71x | 0.85x | 1.12x |
| Standard Library & Data Structures | 9 | 1.00x | 1.33x | 1.39x | 1.48x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.03x | 1.69x | 1.55x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.12x | 1.38x | 1.20x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.00x | 0.90x | 0.97x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 491 ms / 48.7 KiB | 2312 ms / 1993.9 KiB | 484 ms / 94.9 KiB | 650 ms / 303.1 KiB |
| `02_int_crypto` | 523 ms / 32.6 KiB | 2084 ms / 1967.4 KiB | 472 ms / 94.7 KiB | 560 ms / 286.8 KiB |
| `03_parsing_codecs` | 401 ms / 33.0 KiB | 2241 ms / 1983.1 KiB | 779 ms / 99.0 KiB | 689 ms / 299.1 KiB |
| `04_sorting_search` | 424 ms / 41.0 KiB | 2255 ms / 1994.2 KiB | 529 ms / 91.2 KiB | 592 ms / 286.8 KiB |
| `05_graphs` | 218 ms / 33.2 KiB | 2044 ms / 1969.8 KiB | 510 ms / 90.6 KiB | 656 ms / 287.8 KiB |
| `06_stdlib_collections` | 548 ms / 41.2 KiB | 2464 ms / 2023.6 KiB | 720 ms / 99.0 KiB | 660 ms / 280.1 KiB |
| `07_numerical_linalg` | 527 ms / 49.0 KiB | 2231 ms / 1991.5 KiB | 422 ms / 86.7 KiB | 650 ms / 283.2 KiB |
| `08_codecs_hashing` | 221 ms / 24.7 KiB | 2158 ms / 1966.3 KiB | 379 ms / 86.5 KiB | 617 ms / 278.2 KiB |
| `09_dp_search` | 255 ms / 36.8 KiB | 2070 ms / 1975.5 KiB | 395 ms / 86.5 KiB | 622 ms / 280.5 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.452 ms | 1.876 ms | 2.452 ms | 3.352 ms | 2.31x | 1.79x | 1.37x |
| `nbody` | `optimized` | 2.169 ms | 2.285 ms | 2.479 ms | 3.349 ms | 1.54x | 1.47x | 1.35x |
| `mandelbrot` | `idiomatic` | 9.091 ms | 9.229 ms | 9.262 ms | 8.348 ms | 0.92x | 0.90x | 0.90x |
| `mandelbrot` | `optimized` | 635.74 us | 672.43 us | 1.421 ms | 404.87 us | 0.64x | 0.60x | 0.28x |
| `matmul` | `idiomatic` | 1.538 ms | 1.544 ms | 1.573 ms | 1.717 ms | 1.12x | 1.11x | 1.09x |
| `matmul` | `optimized` | 101.07 us | 150.47 us | 549.07 us | 126.04 us | 1.25x | 0.84x | 0.23x |
| `spectral_norm` | `idiomatic` | 6.370 ms | 4.249 ms | 6.798 ms | 6.614 ms | 1.04x | 1.56x | 0.97x |
| `spectral_norm` | `optimized` | 2.018 ms | 1.983 ms | 6.712 ms | 1.558 ms | 0.77x | 0.79x | 0.23x |
| `raytrace_spheres` | `idiomatic` | 507.57 us | 555.75 us | 646.61 us | 848.75 us | 1.67x | 1.53x | 1.31x |
| `raytrace_spheres` | `optimized` | 386.31 us | 447.50 us | 449.66 us | 611.25 us | 1.58x | 1.37x | 1.36x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 710.37 us | 723.67 us | 1.067 ms | 1.619 ms | 2.28x | 2.24x | 1.52x |
| `sieve` | `optimized` | 474.01 us | 489.40 us | 535.27 us | 531.20 us | 1.12x | 1.09x | 0.99x |
| `sha256` | `idiomatic` | 678.85 us | 779.40 us | 681.35 us | 1.174 ms | 1.73x | 1.51x | 1.72x |
| `sha256` | `optimized` | 646.04 us | 681.60 us | 673.14 us | 949.65 us | 1.47x | 1.39x | 1.41x |
| `chacha20` | `idiomatic` | 1.253 ms | 1.360 ms | 1.537 ms | 2.472 ms | 1.97x | 1.82x | 1.61x |
| `chacha20` | `optimized` | 190.29 us | 189.91 us | 543.71 us | 363.95 us | 1.91x | 1.92x | 0.67x |
| `fft` | `idiomatic` | 125.96 us | 130.52 us | 147.29 us | 188.44 us | 1.50x | 1.44x | 1.28x |
| `fft` | `optimized` | 90.78 us | 65.59 us | 122.61 us | 96.41 us | 1.06x | 1.47x | 0.79x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 117.23 us | 62.01 us | 72.86 us | 163.28 us | 1.39x | 2.63x | 2.24x |
| `json_parse` | `optimized` | 60.67 us | 59.54 us | 103.64 us | 85.63 us | 1.41x | 1.44x | 0.83x |
| `csv_parse` | `idiomatic` | 450.99 us | 613.45 us | 416.29 us | 874.39 us | 1.94x | 1.43x | 2.10x |
| `csv_parse` | `optimized` | 283.57 us | 294.44 us | 499.20 us | 437.70 us | 1.54x | 1.49x | 0.88x |
| `base64` | `idiomatic` | 232.76 us | 272.52 us | 271.12 us | 444.55 us | 1.91x | 1.63x | 1.64x |
| `base64` | `optimized` | 210.74 us | 214.90 us | 394.80 us | 244.49 us | 1.16x | 1.14x | 0.62x |
| `lz_compress` | `idiomatic` | 203.12 us | 257.57 us | 268.78 us | 372.54 us | 1.83x | 1.45x | 1.39x |
| `lz_compress` | `optimized` | 187.12 us | 183.56 us | 278.67 us | 220.03 us | 1.18x | 1.20x | 0.79x |
| `expr_eval` | `idiomatic` | 273.28 us | 241.81 us | 339.78 us | 714.20 us | 2.61x | 2.95x | 2.10x |
| `expr_eval` | `optimized` | 251.68 us | 310.53 us | 279.29 us | 463.15 us | 1.84x | 1.49x | 1.66x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.649 ms | 959.58 us | 1.384 ms | 2.782 ms | 0.36x | 2.90x | 2.01x |
| `sort_u64` | `optimized` | 655.36 us | 661.80 us | 788.08 us | 1.048 ms | 1.60x | 1.58x | 1.33x |
| `sort_u32` | `idiomatic` | 7.529 ms | 941.21 us | 1.363 ms | 2.542 ms | 0.34x | 2.70x | 1.86x |
| `sort_u32` | `optimized` | 304.31 us | 299.63 us | 360.42 us | 452.60 us | 1.49x | 1.51x | 1.26x |
| `binary_search` | `idiomatic` | 6.523 ms | 2.012 ms | 6.578 ms | 7.891 ms | 1.21x | 3.92x | 1.20x |
| `binary_search` | `optimized` | 6.546 ms | 1.983 ms | 2.061 ms | 1.730 ms | 0.26x | 0.87x | 0.84x |
| `string_search` | `idiomatic` | 2.793 ms | 3.111 ms | 2.460 ms | 4.658 ms | 1.67x | 1.50x | 1.89x |
| `string_search` | `optimized` | 386.15 us | 389.87 us | 2.036 ms | 791.97 us | 2.05x | 2.03x | 0.39x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 936.84 us | 740.08 us | 709.35 us | 1.145 ms | 1.22x | 1.55x | 1.61x |
| `dijkstra` | `optimized` | 356.67 us | 367.22 us | 400.24 us | 149.49 us | 0.42x | 0.41x | 0.37x |
| `kruskal_mst` | `idiomatic` | 4.549 ms | 691.93 us | 991.80 us | 2.275 ms | 0.50x | 3.29x | 2.29x |
| `kruskal_mst` | `optimized` | 191.04 us | 213.83 us | 235.30 us | 337.17 us | 1.76x | 1.58x | 1.43x |
| `graph_scc_bfs` | `idiomatic` | 284.65 us | 358.64 us | 452.96 us | 798.48 us | 2.81x | 2.23x | 1.76x |
| `graph_scc_bfs` | `optimized` | 390.90 us | 276.39 us | 411.75 us | 599.82 us | 1.53x | 2.17x | 1.46x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.962 ms | 4.813 ms | 2.361 ms | 4.135 ms | 1.40x | 0.86x | 1.75x |
| `hashmap_u64` | `optimized` | 1.042 ms | 1.114 ms | 1.132 ms | 1.379 ms | 1.32x | 1.24x | 1.22x |
| `hashmap_str` | `idiomatic` | 338.42 us | 1.324 ms | 330.56 us | 1.225 ms | 3.62x | 0.93x | 3.71x |
| `hashmap_str` | `optimized` | 129.29 us | 124.62 us | 253.53 us | 96.50 us | 0.75x | 0.77x | 0.38x |
| `btree_ordered` | `stdlib` | 4.155 ms | 3.795 ms | 4.291 ms | 5.188 ms | 1.25x | 1.37x | 1.21x |
| `bitset_ops` | `idiomatic` | 942.19 us | 968.38 us | 4.626 ms | 1.728 ms | 1.83x | 1.78x | 0.37x |
| `bitset_ops` | `optimized` | 174.38 us | 180.71 us | 418.78 us | 242.09 us | 1.39x | 1.34x | 0.58x |
| `lru_cache` | `stdlib` | 643.20 us | 1.943 ms | 962.18 us | 1.919 ms | 2.98x | 0.99x | 1.99x |
| `fenwick_tree` | `stdlib` | 3.928 ms | 2.570 ms | 2.547 ms | 2.910 ms | 0.74x | 1.13x | 1.14x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 113.58 us | 110.25 us | 217.57 us | 161.28 us | 1.42x | 1.46x | 0.74x |
| `lu_solve` | `optimized` | 91.24 us | 84.23 us | 201.45 us | 156.77 us | 1.72x | 1.86x | 0.78x |
| `conv2d_blur` | `idiomatic` | 267.95 us | 270.05 us | 604.21 us | 331.07 us | 1.24x | 1.23x | 0.55x |
| `conv2d_blur` | `optimized` | 109.30 us | 111.70 us | 208.83 us | 164.22 us | 1.50x | 1.47x | 0.79x |
| `prefix_hist` | `idiomatic` | 122.18 us | 193.51 us | 143.52 us | 300.52 us | 2.46x | 1.55x | 2.09x |
| `prefix_hist` | `optimized` | 88.61 us | 92.21 us | 94.58 us | 168.00 us | 1.90x | 1.82x | 1.78x |
| `monte_carlo_pi` | `idiomatic` | 3.706 ms | 2.784 ms | 3.975 ms | 4.441 ms | 1.20x | 1.60x | 1.12x |
| `monte_carlo_pi` | `optimized` | 892.37 us | 965.04 us | 2.471 ms | 1.147 ms | 1.29x | 1.19x | 0.46x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.801 ms | 1.798 ms | 1.800 ms | 1.826 ms | 1.01x | 1.02x | 1.01x |
| `crc32` | `optimized` | 576.15 us | 593.03 us | 619.66 us | 363.43 us | 0.63x | 0.61x | 0.59x |
| `xxhash64` | `idiomatic` | 147.67 us | 243.28 us | 365.19 us | 333.02 us | 2.26x | 1.37x | 0.91x |
| `xxhash64` | `optimized` | 45.09 us | 44.40 us | 192.88 us | 63.30 us | 1.40x | 1.43x | 0.33x |
| `varint_codec` | `idiomatic` | 1.121 ms | 1.255 ms | 1.298 ms | 1.689 ms | 1.51x | 1.35x | 1.30x |
| `varint_codec` | `optimized` | 782.73 us | 789.02 us | 770.92 us | 1.035 ms | 1.32x | 1.31x | 1.34x |
| `utf8_count` | `idiomatic` | 166.71 us | 194.98 us | 132.03 us | 307.54 us | 1.84x | 1.58x | 2.33x |
| `utf8_count` | `optimized` | 59.61 us | 68.77 us | 75.99 us | 35.10 us | 0.59x | 0.51x | 0.46x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 294.71 us | 311.58 us | 240.76 us | 495.24 us | 1.68x | 1.59x | 2.06x |
| `knapsack_dp` | `optimized` | 194.66 us | 192.25 us | 189.07 us | 73.06 us | 0.38x | 0.38x | 0.39x |
| `edit_distance` | `idiomatic` | 544.24 us | 641.16 us | 284.37 us | 441.06 us | 0.81x | 0.69x | 1.55x |
| `edit_distance` | `optimized` | 11.76 us | 12.83 us | 12.53 us | 14.58 us | 1.24x | 1.14x | 1.16x |
| `nqueens_bt` | `idiomatic` | 27.901 ms | 29.038 ms | 27.049 ms | 43.092 ms | 1.54x | 1.48x | 1.59x |
| `nqueens_bt` | `optimized` | 4.210 ms | 4.368 ms | 4.031 ms | 2.580 ms | 0.61x | 0.59x | 0.64x |
| `astar_grid` | `idiomatic` | 1.559 ms | 1.119 ms | 1.473 ms | 1.980 ms | 1.27x | 1.77x | 1.34x |
| `astar_grid` | `optimized` | 901.89 us | 889.36 us | 974.26 us | 947.66 us | 1.05x | 1.07x | 0.97x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
