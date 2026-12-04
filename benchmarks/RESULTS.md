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
| Clang C | 75 | 1.2733× | 15 |
| Rust | 75 | 1.3207× | 16 |
| Upstream Goose | 75 | 1.0385× | 31 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.96x | 1.23x | 1.27x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.94x | 1.01x | 1.42x |
| Best-Case Optimized | 36 | 1.00x | 0.99x | 1.52x | 1.13x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 1.64x | 1.22x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.01x | 1.33x | 1.56x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.08x | 1.28x | 1.67x |
| Sorting & Substring Search | 8 | 1.00x | 0.47x | 0.70x | 0.84x |
| Graph Algorithms | 6 | 1.00x | 0.70x | 0.87x | 1.09x |
| Standard Library & Data Structures | 9 | 1.00x | 1.34x | 1.40x | 1.48x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.02x | 1.71x | 1.55x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.16x | 1.44x | 1.23x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 0.99x | 0.89x | 0.96x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 430 ms / 48.7 KiB | 2180 ms / 1993.9 KiB | 490 ms / 94.9 KiB | 578 ms / 303.1 KiB |
| `02_int_crypto` | 477 ms / 32.6 KiB | 2099 ms / 1967.4 KiB | 513 ms / 94.7 KiB | 552 ms / 286.8 KiB |
| `03_parsing_codecs` | 416 ms / 33.0 KiB | 2274 ms / 1983.1 KiB | 746 ms / 99.0 KiB | 582 ms / 299.1 KiB |
| `04_sorting_search` | 412 ms / 41.0 KiB | 2226 ms / 1994.3 KiB | 496 ms / 91.2 KiB | 580 ms / 286.8 KiB |
| `05_graphs` | 209 ms / 33.2 KiB | 1906 ms / 1969.8 KiB | 432 ms / 90.6 KiB | 587 ms / 287.8 KiB |
| `06_stdlib_collections` | 466 ms / 41.2 KiB | 2325 ms / 2023.6 KiB | 661 ms / 99.0 KiB | 569 ms / 280.1 KiB |
| `07_numerical_linalg` | 449 ms / 49.0 KiB | 1959 ms / 1991.5 KiB | 371 ms / 86.7 KiB | 564 ms / 283.2 KiB |
| `08_codecs_hashing` | 191 ms / 24.7 KiB | 1844 ms / 1966.3 KiB | 324 ms / 86.5 KiB | 573 ms / 278.2 KiB |
| `09_dp_search` | 231 ms / 36.8 KiB | 1904 ms / 1975.5 KiB | 381 ms / 86.5 KiB | 559 ms / 280.5 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.404 ms | 1.797 ms | 2.324 ms | 3.192 ms | 2.27x | 1.78x | 1.37x |
| `nbody` | `optimized` | 2.044 ms | 2.214 ms | 2.384 ms | 3.355 ms | 1.64x | 1.52x | 1.41x |
| `mandelbrot` | `idiomatic` | 8.416 ms | 8.828 ms | 8.895 ms | 8.243 ms | 0.98x | 0.93x | 0.93x |
| `mandelbrot` | `optimized` | 594.33 us | 645.39 us | 1.365 ms | 380.89 us | 0.64x | 0.59x | 0.28x |
| `matmul` | `idiomatic` | 1.446 ms | 1.481 ms | 1.555 ms | 1.673 ms | 1.16x | 1.13x | 1.08x |
| `matmul` | `optimized` | 97.81 us | 143.90 us | 529.58 us | 121.63 us | 1.24x | 0.85x | 0.23x |
| `spectral_norm` | `idiomatic` | 6.054 ms | 4.084 ms | 6.580 ms | 6.345 ms | 1.05x | 1.55x | 0.96x |
| `spectral_norm` | `optimized` | 1.933 ms | 1.935 ms | 6.447 ms | 1.497 ms | 0.77x | 0.77x | 0.23x |
| `raytrace_spheres` | `idiomatic` | 486.17 us | 529.80 us | 611.39 us | 816.98 us | 1.68x | 1.54x | 1.34x |
| `raytrace_spheres` | `optimized` | 366.94 us | 429.06 us | 427.44 us | 585.04 us | 1.59x | 1.36x | 1.37x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 671.85 us | 691.04 us | 1.045 ms | 1.485 ms | 2.21x | 2.15x | 1.42x |
| `sieve` | `optimized` | 470.17 us | 472.64 us | 529.36 us | 510.94 us | 1.09x | 1.08x | 0.97x |
| `sha256` | `idiomatic` | 664.64 us | 741.01 us | 677.42 us | 1.132 ms | 1.70x | 1.53x | 1.67x |
| `sha256` | `optimized` | 643.66 us | 650.49 us | 645.64 us | 945.18 us | 1.47x | 1.45x | 1.46x |
| `chacha20` | `idiomatic` | 1.225 ms | 1.353 ms | 1.510 ms | 2.440 ms | 1.99x | 1.80x | 1.62x |
| `chacha20` | `optimized` | 184.68 us | 183.19 us | 524.65 us | 355.82 us | 1.93x | 1.94x | 0.68x |
| `fft` | `idiomatic` | 122.91 us | 135.35 us | 145.03 us | 181.00 us | 1.47x | 1.34x | 1.25x |
| `fft` | `optimized` | 88.79 us | 69.31 us | 119.61 us | 90.31 us | 1.02x | 1.30x | 0.76x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 114.60 us | 87.65 us | 70.47 us | 157.19 us | 1.37x | 1.79x | 2.23x |
| `json_parse` | `optimized` | 56.87 us | 55.36 us | 100.32 us | 81.66 us | 1.44x | 1.47x | 0.81x |
| `csv_parse` | `idiomatic` | 413.93 us | 479.12 us | 391.91 us | 827.28 us | 2.00x | 1.73x | 2.11x |
| `csv_parse` | `optimized` | 263.04 us | 282.80 us | 470.98 us | 427.45 us | 1.63x | 1.51x | 0.91x |
| `base64` | `idiomatic` | 220.77 us | 263.60 us | 255.91 us | 432.61 us | 1.96x | 1.64x | 1.69x |
| `base64` | `optimized` | 197.29 us | 209.21 us | 372.50 us | 240.74 us | 1.22x | 1.15x | 0.65x |
| `lz_compress` | `idiomatic` | 182.47 us | 259.21 us | 255.92 us | 338.15 us | 1.85x | 1.30x | 1.32x |
| `lz_compress` | `optimized` | 175.51 us | 183.23 us | 267.54 us | 213.89 us | 1.22x | 1.17x | 0.80x |
| `expr_eval` | `idiomatic` | 259.56 us | 258.75 us | 324.89 us | 680.84 us | 2.62x | 2.63x | 2.10x |
| `expr_eval` | `optimized` | 242.31 us | 291.34 us | 272.44 us | 451.49 us | 1.86x | 1.55x | 1.66x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.508 ms | 959.86 us | 1.407 ms | 2.526 ms | 0.34x | 2.63x | 1.80x |
| `sort_u64` | `optimized` | 669.95 us | 658.62 us | 794.71 us | 906.00 us | 1.35x | 1.38x | 1.14x |
| `sort_u32` | `idiomatic` | 7.422 ms | 946.17 us | 1.318 ms | 2.494 ms | 0.34x | 2.64x | 1.89x |
| `sort_u32` | `optimized` | 298.67 us | 304.92 us | 342.76 us | 453.30 us | 1.52x | 1.49x | 1.32x |
| `binary_search` | `idiomatic` | 6.446 ms | 1.995 ms | 6.313 ms | 7.919 ms | 1.23x | 3.97x | 1.25x |
| `binary_search` | `optimized` | 6.619 ms | 1.953 ms | 1.946 ms | 1.872 ms | 0.28x | 0.96x | 0.96x |
| `string_search` | `idiomatic` | 2.720 ms | 3.966 ms | 2.359 ms | 4.493 ms | 1.65x | 1.13x | 1.90x |
| `string_search` | `optimized` | 388.44 us | 395.09 us | 1.915 ms | 744.81 us | 1.92x | 1.89x | 0.39x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 904.65 us | 769.54 us | 725.46 us | 1.183 ms | 1.31x | 1.54x | 1.63x |
| `dijkstra` | `optimized` | 354.43 us | 373.06 us | 417.87 us | 154.84 us | 0.44x | 0.42x | 0.37x |
| `kruskal_mst` | `idiomatic` | 4.571 ms | 711.41 us | 1.025 ms | 2.241 ms | 0.49x | 3.15x | 2.19x |
| `kruskal_mst` | `optimized` | 194.54 us | 224.15 us | 245.20 us | 330.49 us | 1.70x | 1.47x | 1.35x |
| `graph_scc_bfs` | `idiomatic` | 339.53 us | 408.29 us | 513.85 us | 809.82 us | 2.39x | 1.98x | 1.58x |
| `graph_scc_bfs` | `optimized` | 408.21 us | 253.48 us | 433.73 us | 607.62 us | 1.49x | 2.40x | 1.40x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.799 ms | 4.712 ms | 2.298 ms | 3.826 ms | 1.37x | 0.81x | 1.66x |
| `hashmap_u64` | `optimized` | 970.97 us | 1.116 ms | 1.145 ms | 1.301 ms | 1.34x | 1.17x | 1.14x |
| `hashmap_str` | `idiomatic` | 325.71 us | 1.220 ms | 315.99 us | 1.161 ms | 3.56x | 0.95x | 3.67x |
| `hashmap_str` | `optimized` | 122.54 us | 120.00 us | 244.36 us | 92.39 us | 0.75x | 0.77x | 0.38x |
| `btree_ordered` | `stdlib` | 4.001 ms | 3.732 ms | 4.114 ms | 4.900 ms | 1.22x | 1.31x | 1.19x |
| `bitset_ops` | `idiomatic` | 905.28 us | 947.08 us | 4.356 ms | 1.642 ms | 1.81x | 1.73x | 0.38x |
| `bitset_ops` | `optimized` | 174.22 us | 177.36 us | 404.78 us | 229.97 us | 1.32x | 1.30x | 0.57x |
| `lru_cache` | `stdlib` | 619.36 us | 1.906 ms | 914.13 us | 1.849 ms | 2.98x | 0.97x | 2.02x |
| `fenwick_tree` | `stdlib` | 3.637 ms | 2.342 ms | 2.359 ms | 2.795 ms | 0.77x | 1.19x | 1.18x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 107.20 us | 102.72 us | 204.87 us | 151.31 us | 1.41x | 1.47x | 0.74x |
| `lu_solve` | `optimized` | 83.32 us | 78.52 us | 189.71 us | 147.82 us | 1.77x | 1.88x | 0.78x |
| `conv2d_blur` | `idiomatic` | 255.70 us | 254.18 us | 568.17 us | 317.77 us | 1.24x | 1.25x | 0.56x |
| `conv2d_blur` | `optimized` | 102.84 us | 111.11 us | 194.00 us | 152.68 us | 1.48x | 1.37x | 0.79x |
| `prefix_hist` | `idiomatic` | 116.06 us | 173.92 us | 140.85 us | 281.86 us | 2.43x | 1.62x | 2.00x |
| `prefix_hist` | `optimized` | 82.97 us | 87.41 us | 89.00 us | 170.41 us | 2.05x | 1.95x | 1.91x |
| `monte_carlo_pi` | `idiomatic` | 3.527 ms | 2.620 ms | 3.867 ms | 4.116 ms | 1.17x | 1.57x | 1.06x |
| `monte_carlo_pi` | `optimized` | 851.03 us | 910.72 us | 2.351 ms | 1.056 ms | 1.24x | 1.16x | 0.45x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.689 ms | 1.756 ms | 1.753 ms | 1.745 ms | 1.03x | 0.99x | 1.00x |
| `crc32` | `optimized` | 543.58 us | 557.91 us | 595.00 us | 341.46 us | 0.63x | 0.61x | 0.57x |
| `xxhash64` | `idiomatic` | 139.58 us | 232.03 us | 355.82 us | 314.50 us | 2.25x | 1.36x | 0.88x |
| `xxhash64` | `optimized` | 41.68 us | 42.00 us | 187.50 us | 59.84 us | 1.44x | 1.42x | 0.32x |
| `varint_codec` | `idiomatic` | 1.053 ms | 1.248 ms | 1.273 ms | 1.612 ms | 1.53x | 1.29x | 1.27x |
| `varint_codec` | `optimized` | 740.49 us | 755.07 us | 756.73 us | 1.001 ms | 1.35x | 1.33x | 1.32x |
| `utf8_count` | `idiomatic` | 156.70 us | 198.47 us | 133.15 us | 298.90 us | 1.91x | 1.51x | 2.24x |
| `utf8_count` | `optimized` | 55.38 us | 68.58 us | 74.10 us | 33.97 us | 0.61x | 0.50x | 0.46x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 292.24 us | 315.28 us | 234.38 us | 487.49 us | 1.67x | 1.55x | 2.08x |
| `knapsack_dp` | `optimized` | 192.36 us | 165.14 us | 181.74 us | 70.95 us | 0.37x | 0.43x | 0.39x |
| `edit_distance` | `idiomatic` | 545.51 us | 666.58 us | 290.68 us | 429.17 us | 0.79x | 0.64x | 1.48x |
| `edit_distance` | `optimized` | 12.25 us | 12.85 us | 12.33 us | 14.36 us | 1.17x | 1.12x | 1.16x |
| `nqueens_bt` | `idiomatic` | 26.525 ms | 28.280 ms | 26.863 ms | 41.959 ms | 1.58x | 1.48x | 1.56x |
| `nqueens_bt` | `optimized` | 4.139 ms | 4.257 ms | 3.890 ms | 2.525 ms | 0.61x | 0.59x | 0.65x |
| `astar_grid` | `idiomatic` | 1.555 ms | 1.079 ms | 1.420 ms | 1.925 ms | 1.24x | 1.78x | 1.36x |
| `astar_grid` | `optimized` | 875.25 us | 873.92 us | 950.59 us | 926.95 us | 1.06x | 1.06x | 0.98x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
