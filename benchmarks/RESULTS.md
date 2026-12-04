# Dewdrop vs C vs Rust vs Goose — Comprehensive Benchmark Results

## Environment & Compiler Configuration

- **CPU**: `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics`
- **C**: `clang version 23.1.3` (`-O3 -march=native -lm`)
- **Rust**: `rustc 1.99.0 (b940084d7 2026-09-28)` (`-C opt-level=3 -C target-cpu=native -C lto=fat -C codegen-units=1`)
- **Goose**: `goose v2026.4 (runtime dce889723a23)` (`goose build -O2`, upstream release)
- **Dewdrop**: Self-hosted `build/dewdrop-dew -Dtarget=x86_64-v3` (direct-to-SSA ELF64, static zero-libc Linux binary)

## Dew runtime against each competitor

Ratios use per-call medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 75 | 1.3215× | 17 |
| Rust | 75 | 1.3737× | 14 |
| Upstream Goose | 75 | 1.0737× | 30 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.96x | 1.23x | 1.32x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.92x | 1.01x | 1.52x |
| Best-Case Optimized | 36 | 1.00x | 1.00x | 1.53x | 1.14x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 1.54x | 1.16x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.03x | 1.35x | 1.62x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.10x | 1.31x | 1.71x |
| Sorting & Substring Search | 8 | 1.00x | 0.45x | 0.71x | 0.94x |
| Graph Algorithms | 6 | 1.00x | 0.70x | 0.85x | 1.18x |
| Standard Library & Data Structures | 9 | 1.00x | 1.32x | 1.44x | 1.55x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 0.99x | 1.73x | 1.56x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.16x | 1.41x | 1.25x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.01x | 0.93x | 1.05x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 426 ms / 48.7 KiB | 2382 ms / 1993.8 KiB | 626 ms / 94.9 KiB | 586 ms / 303.8 KiB |
| `02_int_crypto` | 482 ms / 32.6 KiB | 2004 ms / 1967.3 KiB | 467 ms / 94.7 KiB | 551 ms / 287.4 KiB |
| `03_parsing_codecs` | 381 ms / 33.0 KiB | 2231 ms / 1983.0 KiB | 670 ms / 99.0 KiB | 545 ms / 299.5 KiB |
| `04_sorting_search` | 399 ms / 41.0 KiB | 2048 ms / 1994.2 KiB | 529 ms / 91.2 KiB | 611 ms / 286.1 KiB |
| `05_graphs` | 224 ms / 33.2 KiB | 1825 ms / 1969.8 KiB | 428 ms / 90.6 KiB | 559 ms / 287.8 KiB |
| `06_stdlib_collections` | 452 ms / 41.2 KiB | 2210 ms / 2023.5 KiB | 627 ms / 99.0 KiB | 572 ms / 280.8 KiB |
| `07_numerical_linalg` | 442 ms / 49.0 KiB | 2058 ms / 1991.4 KiB | 399 ms / 86.7 KiB | 561 ms / 283.8 KiB |
| `08_codecs_hashing` | 178 ms / 24.7 KiB | 1906 ms / 1966.3 KiB | 338 ms / 86.5 KiB | 549 ms / 278.8 KiB |
| `09_dp_search` | 225 ms / 36.8 KiB | 2203 ms / 1975.4 KiB | 394 ms / 86.5 KiB | 573 ms / 282.0 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.369 ms | 1.850 ms | 2.225 ms | 3.057 ms | 2.23x | 1.65x | 1.37x |
| `nbody` | `optimized` | 2.079 ms | 2.321 ms | 2.321 ms | 3.113 ms | 1.50x | 1.34x | 1.34x |
| `mandelbrot` | `idiomatic` | 8.925 ms | 9.378 ms | 8.576 ms | 7.674 ms | 0.86x | 0.82x | 0.89x |
| `mandelbrot` | `optimized` | 620.10 us | 681.48 us | 1.314 ms | 360.63 us | 0.58x | 0.53x | 0.27x |
| `matmul` | `idiomatic` | 1.506 ms | 1.556 ms | 1.463 ms | 1.796 ms | 1.19x | 1.15x | 1.23x |
| `matmul` | `optimized` | 97.07 us | 148.81 us | 510.41 us | 121.88 us | 1.26x | 0.82x | 0.24x |
| `spectral_norm` | `idiomatic` | 6.268 ms | 4.243 ms | 6.413 ms | 6.200 ms | 0.99x | 1.46x | 0.97x |
| `spectral_norm` | `optimized` | 1.973 ms | 1.857 ms | 6.103 ms | 1.462 ms | 0.74x | 0.79x | 0.24x |
| `raytrace_spheres` | `idiomatic` | 500.43 us | 507.17 us | 585.00 us | 785.33 us | 1.57x | 1.55x | 1.34x |
| `raytrace_spheres` | `optimized` | 378.76 us | 409.75 us | 407.87 us | 560.68 us | 1.48x | 1.37x | 1.37x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 623.35 us | 669.64 us | 969.68 us | 1.861 ms | 2.98x | 2.78x | 1.92x |
| `sieve` | `optimized` | 448.07 us | 460.00 us | 499.63 us | 483.88 us | 1.08x | 1.05x | 0.97x |
| `sha256` | `idiomatic` | 627.65 us | 710.15 us | 626.77 us | 1.103 ms | 1.76x | 1.55x | 1.76x |
| `sha256` | `optimized` | 597.49 us | 632.63 us | 627.98 us | 888.89 us | 1.49x | 1.41x | 1.42x |
| `chacha20` | `idiomatic` | 1.135 ms | 1.232 ms | 1.466 ms | 2.309 ms | 2.04x | 1.87x | 1.58x |
| `chacha20` | `optimized` | 172.06 us | 176.99 us | 505.07 us | 328.48 us | 1.91x | 1.86x | 0.65x |
| `fft` | `idiomatic` | 114.78 us | 126.02 us | 133.57 us | 166.62 us | 1.45x | 1.32x | 1.25x |
| `fft` | `optimized` | 82.64 us | 62.81 us | 110.38 us | 82.52 us | 1.00x | 1.31x | 0.75x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 105.76 us | 63.53 us | 65.42 us | 148.47 us | 1.40x | 2.34x | 2.27x |
| `json_parse` | `optimized` | 55.58 us | 60.63 us | 93.69 us | 78.13 us | 1.41x | 1.29x | 0.83x |
| `csv_parse` | `idiomatic` | 413.25 us | 593.02 us | 373.10 us | 778.63 us | 1.88x | 1.31x | 2.09x |
| `csv_parse` | `optimized` | 254.45 us | 282.01 us | 460.74 us | 400.37 us | 1.57x | 1.42x | 0.87x |
| `base64` | `idiomatic` | 206.71 us | 262.27 us | 261.07 us | 412.29 us | 1.99x | 1.57x | 1.58x |
| `base64` | `optimized` | 187.02 us | 212.04 us | 363.61 us | 240.03 us | 1.28x | 1.13x | 0.66x |
| `lz_compress` | `idiomatic` | 174.70 us | 243.43 us | 254.72 us | 337.79 us | 1.93x | 1.39x | 1.33x |
| `lz_compress` | `optimized` | 164.45 us | 177.91 us | 267.37 us | 211.31 us | 1.28x | 1.19x | 0.79x |
| `expr_eval` | `idiomatic` | 249.31 us | 225.59 us | 324.25 us | 725.16 us | 2.91x | 3.21x | 2.24x |
| `expr_eval` | `optimized` | 235.22 us | 290.01 us | 269.88 us | 454.16 us | 1.93x | 1.57x | 1.68x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.572 ms | 898.92 us | 1.296 ms | 3.530 ms | 0.47x | 3.93x | 2.72x |
| `sort_u64` | `optimized` | 607.74 us | 612.87 us | 737.06 us | 854.08 us | 1.41x | 1.39x | 1.16x |
| `sort_u32` | `idiomatic` | 7.263 ms | 880.85 us | 1.287 ms | 3.529 ms | 0.49x | 4.01x | 2.74x |
| `sort_u32` | `optimized` | 281.33 us | 283.54 us | 334.31 us | 422.05 us | 1.50x | 1.49x | 1.26x |
| `binary_search` | `idiomatic` | 5.939 ms | 1.949 ms | 6.129 ms | 6.950 ms | 1.17x | 3.57x | 1.13x |
| `binary_search` | `optimized` | 5.796 ms | 1.860 ms | 1.909 ms | 1.841 ms | 0.32x | 0.99x | 0.96x |
| `string_search` | `idiomatic` | 2.556 ms | 2.909 ms | 2.286 ms | 4.403 ms | 1.72x | 1.51x | 1.93x |
| `string_search` | `optimized` | 373.74 us | 387.28 us | 1.907 ms | 754.18 us | 2.02x | 1.95x | 0.40x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 881.53 us | 682.68 us | 675.99 us | 1.134 ms | 1.29x | 1.66x | 1.68x |
| `dijkstra` | `optimized` | 340.00 us | 342.04 us | 378.02 us | 139.64 us | 0.41x | 0.41x | 0.37x |
| `kruskal_mst` | `idiomatic` | 4.220 ms | 649.54 us | 917.35 us | 2.839 ms | 0.67x | 4.37x | 3.10x |
| `kruskal_mst` | `optimized` | 176.04 us | 194.53 us | 212.10 us | 309.54 us | 1.76x | 1.59x | 1.46x |
| `graph_scc_bfs` | `idiomatic` | 272.70 us | 351.49 us | 423.97 us | 780.68 us | 2.86x | 2.22x | 1.84x |
| `graph_scc_bfs` | `optimized` | 362.01 us | 258.00 us | 386.38 us | 555.67 us | 1.53x | 2.15x | 1.44x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.662 ms | 4.377 ms | 2.084 ms | 4.008 ms | 1.51x | 0.92x | 1.92x |
| `hashmap_u64` | `optimized` | 974.45 us | 1.031 ms | 1.017 ms | 1.357 ms | 1.39x | 1.32x | 1.33x |
| `hashmap_str` | `idiomatic` | 310.37 us | 1.222 ms | 297.84 us | 1.105 ms | 3.56x | 0.90x | 3.71x |
| `hashmap_str` | `optimized` | 118.39 us | 115.25 us | 233.57 us | 88.86 us | 0.75x | 0.77x | 0.38x |
| `btree_ordered` | `stdlib` | 3.831 ms | 3.418 ms | 4.205 ms | 4.798 ms | 1.25x | 1.40x | 1.14x |
| `bitset_ops` | `idiomatic` | 838.41 us | 878.34 us | 4.485 ms | 1.597 ms | 1.91x | 1.82x | 0.36x |
| `bitset_ops` | `optimized` | 156.57 us | 163.89 us | 407.62 us | 230.33 us | 1.47x | 1.41x | 0.57x |
| `lru_cache` | `stdlib` | 585.62 us | 1.779 ms | 906.69 us | 1.846 ms | 3.15x | 1.04x | 2.04x |
| `fenwick_tree` | `stdlib` | 3.518 ms | 2.234 ms | 2.634 ms | 2.860 ms | 0.81x | 1.28x | 1.09x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 107.73 us | 97.92 us | 198.23 us | 148.77 us | 1.38x | 1.52x | 0.75x |
| `lu_solve` | `optimized` | 84.30 us | 75.86 us | 189.70 us | 142.81 us | 1.69x | 1.88x | 0.75x |
| `conv2d_blur` | `idiomatic` | 263.27 us | 250.34 us | 581.13 us | 306.63 us | 1.16x | 1.22x | 0.53x |
| `conv2d_blur` | `optimized` | 100.61 us | 97.65 us | 198.49 us | 151.66 us | 1.51x | 1.55x | 0.76x |
| `prefix_hist` | `idiomatic` | 112.97 us | 170.69 us | 136.54 us | 311.75 us | 2.76x | 1.83x | 2.28x |
| `prefix_hist` | `optimized` | 79.77 us | 83.93 us | 89.49 us | 178.54 us | 2.24x | 2.13x | 2.00x |
| `monte_carlo_pi` | `idiomatic` | 3.411 ms | 2.552 ms | 3.889 ms | 3.990 ms | 1.17x | 1.56x | 1.03x |
| `monte_carlo_pi` | `optimized` | 846.16 us | 899.13 us | 2.407 ms | 1.021 ms | 1.21x | 1.14x | 0.42x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.659 ms | 1.737 ms | 1.708 ms | 1.780 ms | 1.07x | 1.02x | 1.04x |
| `crc32` | `optimized` | 531.83 us | 558.58 us | 582.57 us | 332.13 us | 0.62x | 0.59x | 0.57x |
| `xxhash64` | `idiomatic` | 135.55 us | 224.63 us | 342.83 us | 312.18 us | 2.30x | 1.39x | 0.91x |
| `xxhash64` | `optimized` | 40.99 us | 42.69 us | 182.77 us | 59.71 us | 1.46x | 1.40x | 0.33x |
| `varint_codec` | `idiomatic` | 1.020 ms | 1.231 ms | 1.245 ms | 1.617 ms | 1.59x | 1.31x | 1.30x |
| `varint_codec` | `optimized` | 718.29 us | 723.00 us | 721.31 us | 974.81 us | 1.36x | 1.35x | 1.35x |
| `utf8_count` | `idiomatic` | 153.35 us | 186.00 us | 123.94 us | 323.90 us | 2.11x | 1.74x | 2.61x |
| `utf8_count` | `optimized` | 55.63 us | 64.76 us | 70.36 us | 33.32 us | 0.60x | 0.51x | 0.47x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 276.63 us | 297.04 us | 225.67 us | 452.43 us | 1.64x | 1.52x | 2.00x |
| `knapsack_dp` | `optimized` | 185.87 us | 182.47 us | 173.32 us | 74.15 us | 0.40x | 0.41x | 0.43x |
| `edit_distance` | `idiomatic` | 516.70 us | 608.59 us | 269.60 us | 476.96 us | 0.92x | 0.78x | 1.77x |
| `edit_distance` | `optimized` | 11.15 us | 12.12 us | 12.22 us | 15.08 us | 1.35x | 1.24x | 1.23x |
| `nqueens_bt` | `idiomatic` | 25.606 ms | 28.104 ms | 27.025 ms | 43.168 ms | 1.69x | 1.54x | 1.60x |
| `nqueens_bt` | `optimized` | 3.956 ms | 4.087 ms | 4.028 ms | 2.454 ms | 0.62x | 0.60x | 0.61x |
| `astar_grid` | `idiomatic` | 1.493 ms | 1.053 ms | 1.453 ms | 2.502 ms | 1.68x | 2.38x | 1.72x |
| `astar_grid` | `optimized` | 857.93 us | 840.90 us | 1.050 ms | 911.35 us | 1.06x | 1.08x | 0.87x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
