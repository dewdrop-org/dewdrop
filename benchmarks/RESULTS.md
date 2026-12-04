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
| Clang C | 75 | 1.3330× | 15 |
| Rust | 75 | 1.3991× | 14 |
| Upstream Goose | 75 | 1.0840× | 30 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.95x | 1.23x | 1.33x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.91x | 1.01x | 1.53x |
| Best-Case Optimized | 36 | 1.00x | 1.00x | 1.53x | 1.15x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.05x | 1.67x | 1.23x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.05x | 1.36x | 1.63x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.04x | 1.30x | 1.73x |
| Sorting & Substring Search | 8 | 1.00x | 0.46x | 0.73x | 0.96x |
| Graph Algorithms | 6 | 1.00x | 0.70x | 0.85x | 1.23x |
| Standard Library & Data Structures | 9 | 1.00x | 1.30x | 1.35x | 1.52x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.01x | 1.72x | 1.62x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.12x | 1.38x | 1.20x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.02x | 0.91x | 1.01x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 423 ms / 48.7 KiB | 2026 ms / 1993.8 KiB | 477 ms / 94.9 KiB | 549 ms / 310.2 KiB |
| `02_int_crypto` | 477 ms / 32.6 KiB | 1887 ms / 1967.3 KiB | 473 ms / 94.7 KiB | 548 ms / 291.7 KiB |
| `03_parsing_codecs` | 383 ms / 33.0 KiB | 2008 ms / 1983.0 KiB | 683 ms / 99.0 KiB | 572 ms / 304.7 KiB |
| `04_sorting_search` | 406 ms / 41.0 KiB | 1962 ms / 1994.2 KiB | 474 ms / 91.2 KiB | 550 ms / 290.5 KiB |
| `05_graphs` | 207 ms / 33.2 KiB | 1815 ms / 1969.8 KiB | 427 ms / 90.6 KiB | 559 ms / 293.5 KiB |
| `06_stdlib_collections` | 452 ms / 41.2 KiB | 2138 ms / 2023.5 KiB | 625 ms / 99.0 KiB | 555 ms / 285.1 KiB |
| `07_numerical_linalg` | 445 ms / 49.0 KiB | 1904 ms / 1991.4 KiB | 377 ms / 86.7 KiB | 544 ms / 288.2 KiB |
| `08_codecs_hashing` | 177 ms / 24.7 KiB | 1794 ms / 1966.3 KiB | 323 ms / 86.5 KiB | 546 ms / 283.2 KiB |
| `09_dp_search` | 225 ms / 36.8 KiB | 1841 ms / 1975.4 KiB | 423 ms / 86.5 KiB | 664 ms / 286.3 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.431 ms | 1.764 ms | 2.224 ms | 3.719 ms | 2.60x | 2.11x | 1.67x |
| `nbody` | `optimized` | 2.058 ms | 2.105 ms | 2.402 ms | 3.163 ms | 1.54x | 1.50x | 1.32x |
| `mandelbrot` | `idiomatic` | 8.689 ms | 8.409 ms | 9.015 ms | 7.717 ms | 0.89x | 0.92x | 0.86x |
| `mandelbrot` | `optimized` | 605.75 us | 616.74 us | 1.414 ms | 361.10 us | 0.60x | 0.59x | 0.26x |
| `matmul` | `idiomatic` | 1.394 ms | 1.429 ms | 1.692 ms | 1.816 ms | 1.30x | 1.27x | 1.07x |
| `matmul` | `optimized` | 93.63 us | 141.49 us | 543.97 us | 121.80 us | 1.30x | 0.86x | 0.22x |
| `spectral_norm` | `idiomatic` | 5.800 ms | 3.907 ms | 6.629 ms | 6.102 ms | 1.05x | 1.56x | 0.92x |
| `spectral_norm` | `optimized` | 1.846 ms | 1.812 ms | 6.183 ms | 1.424 ms | 0.77x | 0.79x | 0.23x |
| `raytrace_spheres` | `idiomatic` | 462.42 us | 506.30 us | 583.44 us | 780.25 us | 1.69x | 1.54x | 1.34x |
| `raytrace_spheres` | `optimized` | 351.33 us | 408.97 us | 407.77 us | 565.04 us | 1.61x | 1.38x | 1.39x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 634.67 us | 687.50 us | 965.85 us | 1.651 ms | 2.60x | 2.40x | 1.71x |
| `sieve` | `optimized` | 438.37 us | 455.62 us | 500.13 us | 490.82 us | 1.12x | 1.08x | 0.98x |
| `sha256` | `idiomatic` | 608.66 us | 710.69 us | 626.60 us | 1.101 ms | 1.81x | 1.55x | 1.76x |
| `sha256` | `optimized` | 595.56 us | 661.79 us | 619.87 us | 889.03 us | 1.49x | 1.34x | 1.43x |
| `chacha20` | `idiomatic` | 1.134 ms | 1.311 ms | 1.444 ms | 2.376 ms | 2.10x | 1.81x | 1.65x |
| `chacha20` | `optimized` | 171.64 us | 172.12 us | 504.09 us | 328.85 us | 1.92x | 1.91x | 0.65x |
| `fft` | `idiomatic` | 113.91 us | 126.12 us | 136.43 us | 171.43 us | 1.50x | 1.36x | 1.26x |
| `fft` | `optimized` | 81.65 us | 65.38 us | 113.31 us | 87.18 us | 1.07x | 1.33x | 0.77x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 108.66 us | 58.38 us | 65.12 us | 151.47 us | 1.39x | 2.59x | 2.33x |
| `json_parse` | `optimized` | 55.47 us | 54.80 us | 93.63 us | 80.80 us | 1.46x | 1.47x | 0.86x |
| `csv_parse` | `idiomatic` | 389.56 us | 545.31 us | 377.67 us | 768.51 us | 1.97x | 1.41x | 2.03x |
| `csv_parse` | `optimized` | 255.02 us | 265.58 us | 457.98 us | 399.31 us | 1.57x | 1.50x | 0.87x |
| `base64` | `idiomatic` | 207.66 us | 244.13 us | 256.04 us | 409.58 us | 1.97x | 1.68x | 1.60x |
| `base64` | `optimized` | 187.06 us | 194.64 us | 362.37 us | 226.76 us | 1.21x | 1.17x | 0.63x |
| `lz_compress` | `idiomatic` | 174.82 us | 234.06 us | 248.15 us | 317.07 us | 1.81x | 1.35x | 1.28x |
| `lz_compress` | `optimized` | 165.12 us | 167.49 us | 268.15 us | 199.51 us | 1.21x | 1.19x | 0.74x |
| `expr_eval` | `idiomatic` | 243.69 us | 223.96 us | 317.02 us | 704.92 us | 2.89x | 3.15x | 2.22x |
| `expr_eval` | `optimized` | 238.07 us | 290.16 us | 264.21 us | 590.15 us | 2.48x | 2.03x | 2.23x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.151 ms | 895.42 us | 1.297 ms | 3.567 ms | 0.50x | 3.98x | 2.75x |
| `sort_u64` | `optimized` | 617.67 us | 626.08 us | 729.12 us | 846.88 us | 1.37x | 1.35x | 1.16x |
| `sort_u32` | `idiomatic` | 6.965 ms | 879.54 us | 1.284 ms | 3.567 ms | 0.51x | 4.06x | 2.78x |
| `sort_u32` | `optimized` | 281.46 us | 282.16 us | 333.89 us | 420.45 us | 1.49x | 1.49x | 1.26x |
| `binary_search` | `idiomatic` | 5.722 ms | 1.876 ms | 6.048 ms | 7.204 ms | 1.26x | 3.84x | 1.19x |
| `binary_search` | `optimized` | 5.734 ms | 1.875 ms | 1.895 ms | 1.840 ms | 0.32x | 0.98x | 0.97x |
| `string_search` | `idiomatic` | 2.545 ms | 2.936 ms | 2.282 ms | 4.390 ms | 1.72x | 1.50x | 1.92x |
| `string_search` | `optimized` | 358.49 us | 370.93 us | 1.876 ms | 710.89 us | 1.98x | 1.92x | 0.38x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 878.95 us | 669.02 us | 664.07 us | 1.086 ms | 1.24x | 1.62x | 1.64x |
| `dijkstra` | `optimized` | 338.26 us | 337.82 us | 373.66 us | 139.32 us | 0.41x | 0.41x | 0.37x |
| `kruskal_mst` | `idiomatic` | 4.207 ms | 651.14 us | 925.11 us | 2.905 ms | 0.69x | 4.46x | 3.14x |
| `kruskal_mst` | `optimized` | 179.01 us | 199.29 us | 214.12 us | 312.21 us | 1.74x | 1.57x | 1.46x |
| `graph_scc_bfs` | `idiomatic` | 272.34 us | 328.44 us | 425.54 us | 939.89 us | 3.45x | 2.86x | 2.21x |
| `graph_scc_bfs` | `optimized` | 358.78 us | 268.23 us | 386.10 us | 586.03 us | 1.63x | 2.18x | 1.52x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.915 ms | 4.357 ms | 2.065 ms | 3.965 ms | 1.36x | 0.91x | 1.92x |
| `hashmap_u64` | `optimized` | 985.68 us | 1.042 ms | 1.011 ms | 1.288 ms | 1.31x | 1.24x | 1.27x |
| `hashmap_str` | `idiomatic` | 315.21 us | 1.224 ms | 298.01 us | 1.202 ms | 3.81x | 0.98x | 4.03x |
| `hashmap_str` | `optimized` | 121.79 us | 116.01 us | 236.81 us | 92.73 us | 0.76x | 0.80x | 0.39x |
| `btree_ordered` | `stdlib` | 3.888 ms | 3.404 ms | 3.826 ms | 4.910 ms | 1.26x | 1.44x | 1.28x |
| `bitset_ops` | `idiomatic` | 845.39 us | 868.44 us | 4.154 ms | 1.590 ms | 1.88x | 1.83x | 0.38x |
| `bitset_ops` | `optimized` | 156.90 us | 165.01 us | 381.76 us | 218.41 us | 1.39x | 1.32x | 0.57x |
| `lru_cache` | `stdlib` | 589.08 us | 1.802 ms | 878.19 us | 1.960 ms | 3.33x | 1.09x | 2.23x |
| `fenwick_tree` | `stdlib` | 3.574 ms | 2.274 ms | 2.245 ms | 2.806 ms | 0.79x | 1.23x | 1.25x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 105.18 us | 97.94 us | 197.99 us | 151.96 us | 1.44x | 1.55x | 0.77x |
| `lu_solve` | `optimized` | 80.62 us | 76.02 us | 191.66 us | 142.83 us | 1.77x | 1.88x | 0.75x |
| `conv2d_blur` | `idiomatic` | 245.64 us | 247.70 us | 567.33 us | 305.72 us | 1.24x | 1.23x | 0.54x |
| `conv2d_blur` | `optimized` | 100.72 us | 101.53 us | 192.87 us | 152.38 us | 1.51x | 1.50x | 0.79x |
| `prefix_hist` | `idiomatic` | 112.57 us | 170.40 us | 136.08 us | 311.44 us | 2.77x | 1.83x | 2.29x |
| `prefix_hist` | `optimized` | 80.28 us | 83.77 us | 90.04 us | 183.80 us | 2.29x | 2.19x | 2.04x |
| `monte_carlo_pi` | `idiomatic` | 3.546 ms | 2.538 ms | 3.766 ms | 4.197 ms | 1.18x | 1.65x | 1.11x |
| `monte_carlo_pi` | `optimized` | 845.54 us | 886.31 us | 2.274 ms | 1.084 ms | 1.28x | 1.22x | 0.48x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.710 ms | 1.659 ms | 1.656 ms | 1.730 ms | 1.01x | 1.04x | 1.04x |
| `crc32` | `optimized` | 532.50 us | 546.11 us | 562.02 us | 332.48 us | 0.62x | 0.61x | 0.59x |
| `xxhash64` | `idiomatic` | 136.66 us | 218.58 us | 333.75 us | 306.39 us | 2.24x | 1.40x | 0.92x |
| `xxhash64` | `optimized` | 41.18 us | 40.78 us | 175.96 us | 58.37 us | 1.42x | 1.43x | 0.33x |
| `varint_codec` | `idiomatic` | 1.014 ms | 1.185 ms | 1.189 ms | 1.526 ms | 1.50x | 1.29x | 1.28x |
| `varint_codec` | `optimized` | 713.17 us | 702.26 us | 704.43 us | 972.31 us | 1.36x | 1.38x | 1.38x |
| `utf8_count` | `idiomatic` | 152.32 us | 172.39 us | 125.56 us | 281.61 us | 1.85x | 1.63x | 2.24x |
| `utf8_count` | `optimized` | 53.93 us | 63.12 us | 68.01 us | 31.30 us | 0.58x | 0.50x | 0.46x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 268.54 us | 279.99 us | 227.70 us | 402.28 us | 1.50x | 1.44x | 1.77x |
| `knapsack_dp` | `optimized` | 177.21 us | 176.83 us | 174.57 us | 66.22 us | 0.37x | 0.37x | 0.38x |
| `edit_distance` | `idiomatic` | 500.04 us | 588.02 us | 271.56 us | 439.63 us | 0.88x | 0.75x | 1.62x |
| `edit_distance` | `optimized` | 10.81 us | 11.73 us | 11.45 us | 13.33 us | 1.23x | 1.14x | 1.16x |
| `nqueens_bt` | `idiomatic` | 24.188 ms | 26.770 ms | 24.641 ms | 40.552 ms | 1.68x | 1.51x | 1.65x |
| `nqueens_bt` | `optimized` | 3.947 ms | 4.141 ms | 3.678 ms | 2.318 ms | 0.59x | 0.56x | 0.63x |
| `astar_grid` | `idiomatic` | 1.422 ms | 1.043 ms | 1.359 ms | 2.408 ms | 1.69x | 2.31x | 1.77x |
| `astar_grid` | `optimized` | 828.39 us | 833.53 us | 894.33 us | 878.05 us | 1.06x | 1.05x | 0.98x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
