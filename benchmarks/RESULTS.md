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
| Clang C | 75 | 1.3274× | 15 |
| Rust | 75 | 1.3827× | 15 |
| Upstream Goose | 75 | 1.0736× | 29 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.96x | 1.24x | 1.33x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.92x | 1.02x | 1.52x |
| Best-Case Optimized | 36 | 1.00x | 1.01x | 1.52x | 1.15x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 1.63x | 1.32x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.08x | 1.35x | 1.64x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.03x | 1.38x | 1.65x |
| Sorting & Substring Search | 8 | 1.00x | 0.49x | 0.74x | 0.93x |
| Graph Algorithms | 6 | 1.00x | 0.69x | 0.87x | 1.22x |
| Standard Library & Data Structures | 9 | 1.00x | 1.32x | 1.40x | 1.55x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.01x | 1.69x | 1.57x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.10x | 1.35x | 1.17x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.00x | 0.89x | 1.01x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 432 ms / 48.7 KiB | 2065 ms / 1993.8 KiB | 484 ms / 94.9 KiB | 619 ms / 303.2 KiB |
| `02_int_crypto` | 514 ms / 32.6 KiB | 1957 ms / 1967.3 KiB | 472 ms / 94.7 KiB | 595 ms / 286.9 KiB |
| `03_parsing_codecs` | 387 ms / 33.0 KiB | 2046 ms / 1983.0 KiB | 673 ms / 99.0 KiB | 559 ms / 298.9 KiB |
| `04_sorting_search` | 392 ms / 41.0 KiB | 2019 ms / 1994.2 KiB | 485 ms / 91.2 KiB | 561 ms / 285.5 KiB |
| `05_graphs` | 210 ms / 33.2 KiB | 1861 ms / 1969.8 KiB | 428 ms / 90.6 KiB | 558 ms / 287.2 KiB |
| `06_stdlib_collections` | 520 ms / 41.2 KiB | 2452 ms / 2023.5 KiB | 640 ms / 99.0 KiB | 543 ms / 280.2 KiB |
| `07_numerical_linalg` | 443 ms / 49.0 KiB | 2109 ms / 1991.4 KiB | 392 ms / 86.7 KiB | 550 ms / 283.2 KiB |
| `08_codecs_hashing` | 179 ms / 24.7 KiB | 1853 ms / 1966.3 KiB | 332 ms / 86.5 KiB | 556 ms / 278.3 KiB |
| `09_dp_search` | 226 ms / 36.8 KiB | 1886 ms / 1975.4 KiB | 376 ms / 86.5 KiB | 552 ms / 281.4 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.361 ms | 1.770 ms | 2.322 ms | 3.168 ms | 2.33x | 1.79x | 1.36x |
| `nbody` | `optimized` | 2.084 ms | 2.199 ms | 2.368 ms | 3.197 ms | 1.53x | 1.45x | 1.35x |
| `mandelbrot` | `idiomatic` | 8.367 ms | 8.547 ms | 8.665 ms | 8.291 ms | 0.99x | 0.97x | 0.96x |
| `mandelbrot` | `optimized` | 590.20 us | 628.93 us | 1.357 ms | 401.67 us | 0.68x | 0.64x | 0.30x |
| `matmul` | `idiomatic` | 1.450 ms | 1.497 ms | 1.468 ms | 1.881 ms | 1.30x | 1.26x | 1.28x |
| `matmul` | `optimized` | 96.27 us | 143.40 us | 525.81 us | 127.79 us | 1.33x | 0.89x | 0.24x |
| `spectral_norm` | `idiomatic` | 5.988 ms | 3.980 ms | 6.541 ms | 8.145 ms | 1.36x | 2.05x | 1.25x |
| `spectral_norm` | `optimized` | 1.920 ms | 1.894 ms | 6.195 ms | 1.649 ms | 0.86x | 0.87x | 0.27x |
| `raytrace_spheres` | `idiomatic` | 477.51 us | 516.07 us | 603.95 us | 843.07 us | 1.77x | 1.63x | 1.40x |
| `raytrace_spheres` | `optimized` | 363.97 us | 419.25 us | 423.85 us | 693.09 us | 1.90x | 1.65x | 1.64x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 662.83 us | 713.93 us | 1.083 ms | 1.755 ms | 2.65x | 2.46x | 1.62x |
| `sieve` | `optimized` | 451.42 us | 607.34 us | 520.78 us | 508.77 us | 1.13x | 0.84x | 0.98x |
| `sha256` | `idiomatic` | 631.19 us | 766.01 us | 649.23 us | 1.160 ms | 1.84x | 1.51x | 1.79x |
| `sha256` | `optimized` | 610.59 us | 651.61 us | 638.08 us | 939.95 us | 1.54x | 1.44x | 1.47x |
| `chacha20` | `idiomatic` | 1.179 ms | 1.284 ms | 1.476 ms | 2.425 ms | 2.06x | 1.89x | 1.64x |
| `chacha20` | `optimized` | 177.96 us | 178.03 us | 522.00 us | 354.52 us | 1.99x | 1.99x | 0.68x |
| `fft` | `idiomatic` | 119.01 us | 129.12 us | 136.65 us | 176.75 us | 1.49x | 1.37x | 1.29x |
| `fft` | `optimized` | 85.94 us | 70.78 us | 112.68 us | 86.24 us | 1.00x | 1.22x | 0.77x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 110.43 us | 59.60 us | 127.28 us | 154.84 us | 1.40x | 2.60x | 1.22x |
| `json_parse` | `optimized` | 57.31 us | 56.22 us | 103.82 us | 79.83 us | 1.39x | 1.42x | 0.77x |
| `csv_parse` | `idiomatic` | 431.29 us | 579.97 us | 397.00 us | 801.66 us | 1.86x | 1.38x | 2.02x |
| `csv_parse` | `optimized` | 263.56 us | 273.65 us | 477.02 us | 418.21 us | 1.59x | 1.53x | 0.88x |
| `base64` | `idiomatic` | 216.20 us | 253.24 us | 258.13 us | 420.86 us | 1.95x | 1.66x | 1.63x |
| `base64` | `optimized` | 195.09 us | 202.06 us | 373.98 us | 234.57 us | 1.20x | 1.16x | 0.63x |
| `lz_compress` | `idiomatic` | 181.46 us | 244.26 us | 256.76 us | 327.02 us | 1.80x | 1.34x | 1.27x |
| `lz_compress` | `optimized` | 169.23 us | 172.57 us | 268.31 us | 205.20 us | 1.21x | 1.19x | 0.76x |
| `expr_eval` | `idiomatic` | 259.62 us | 234.54 us | 326.63 us | 708.25 us | 2.73x | 3.02x | 2.17x |
| `expr_eval` | `optimized` | 241.21 us | 301.50 us | 269.64 us | 447.76 us | 1.86x | 1.49x | 1.66x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.435 ms | 918.62 us | 1.405 ms | 3.687 ms | 0.50x | 4.01x | 2.62x |
| `sort_u64` | `optimized` | 614.63 us | 680.67 us | 792.51 us | 872.08 us | 1.42x | 1.28x | 1.10x |
| `sort_u32` | `idiomatic` | 7.370 ms | 952.49 us | 1.364 ms | 3.597 ms | 0.49x | 3.78x | 2.64x |
| `sort_u32` | `optimized` | 288.52 us | 319.84 us | 353.55 us | 430.31 us | 1.49x | 1.35x | 1.22x |
| `binary_search` | `idiomatic` | 6.006 ms | 2.175 ms | 6.325 ms | 7.157 ms | 1.19x | 3.29x | 1.13x |
| `binary_search` | `optimized` | 6.009 ms | 2.007 ms | 1.959 ms | 1.630 ms | 0.27x | 0.81x | 0.83x |
| `string_search` | `idiomatic` | 2.618 ms | 3.075 ms | 2.366 ms | 4.468 ms | 1.71x | 1.45x | 1.89x |
| `string_search` | `optimized` | 365.89 us | 407.20 us | 1.908 ms | 756.05 us | 2.07x | 1.86x | 0.40x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 916.70 us | 694.33 us | 679.59 us | 1.140 ms | 1.24x | 1.64x | 1.68x |
| `dijkstra` | `optimized` | 344.24 us | 347.41 us | 383.14 us | 142.82 us | 0.41x | 0.41x | 0.37x |
| `kruskal_mst` | `idiomatic` | 4.358 ms | 664.18 us | 943.41 us | 2.987 ms | 0.69x | 4.50x | 3.17x |
| `kruskal_mst` | `optimized` | 181.08 us | 202.65 us | 230.62 us | 335.30 us | 1.85x | 1.65x | 1.45x |
| `graph_scc_bfs` | `idiomatic` | 269.53 us | 348.48 us | 458.52 us | 845.72 us | 3.14x | 2.43x | 1.84x |
| `graph_scc_bfs` | `optimized` | 376.12 us | 251.19 us | 408.11 us | 604.22 us | 1.61x | 2.41x | 1.48x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.930 ms | 4.700 ms | 2.293 ms | 3.975 ms | 1.36x | 0.85x | 1.73x |
| `hashmap_u64` | `optimized` | 1.015 ms | 1.093 ms | 1.095 ms | 1.343 ms | 1.32x | 1.23x | 1.23x |
| `hashmap_str` | `idiomatic` | 329.33 us | 1.248 ms | 325.30 us | 1.166 ms | 3.54x | 0.93x | 3.59x |
| `hashmap_str` | `optimized` | 109.65 us | 103.94 us | 231.31 us | 99.25 us | 0.91x | 0.95x | 0.43x |
| `btree_ordered` | `stdlib` | 4.028 ms | 3.634 ms | 4.135 ms | 5.287 ms | 1.31x | 1.45x | 1.28x |
| `bitset_ops` | `idiomatic` | 902.93 us | 950.59 us | 4.358 ms | 1.728 ms | 1.91x | 1.82x | 0.40x |
| `bitset_ops` | `optimized` | 167.93 us | 177.15 us | 403.98 us | 241.36 us | 1.44x | 1.36x | 0.60x |
| `lru_cache` | `stdlib` | 636.21 us | 1.893 ms | 929.23 us | 1.991 ms | 3.13x | 1.05x | 2.14x |
| `fenwick_tree` | `stdlib` | 3.789 ms | 2.517 ms | 2.535 ms | 3.036 ms | 0.80x | 1.21x | 1.20x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 108.07 us | 103.72 us | 209.07 us | 155.09 us | 1.44x | 1.50x | 0.74x |
| `lu_solve` | `optimized` | 84.71 us | 79.68 us | 192.13 us | 151.57 us | 1.79x | 1.90x | 0.79x |
| `conv2d_blur` | `idiomatic` | 264.00 us | 265.16 us | 593.47 us | 322.86 us | 1.22x | 1.22x | 0.54x |
| `conv2d_blur` | `optimized` | 107.53 us | 103.54 us | 202.91 us | 156.46 us | 1.46x | 1.51x | 0.77x |
| `prefix_hist` | `idiomatic` | 119.30 us | 177.98 us | 138.55 us | 327.17 us | 2.74x | 1.84x | 2.36x |
| `prefix_hist` | `optimized` | 85.22 us | 89.62 us | 90.53 us | 176.02 us | 2.07x | 1.96x | 1.94x |
| `monte_carlo_pi` | `idiomatic` | 3.667 ms | 2.725 ms | 3.938 ms | 4.270 ms | 1.16x | 1.57x | 1.08x |
| `monte_carlo_pi` | `optimized` | 886.63 us | 945.29 us | 2.439 ms | 1.096 ms | 1.24x | 1.16x | 0.45x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.771 ms | 1.781 ms | 1.781 ms | 1.803 ms | 1.02x | 1.01x | 1.01x |
| `crc32` | `optimized` | 578.70 us | 587.85 us | 607.00 us | 353.43 us | 0.61x | 0.60x | 0.58x |
| `xxhash64` | `idiomatic` | 147.20 us | 238.10 us | 359.65 us | 325.15 us | 2.21x | 1.37x | 0.90x |
| `xxhash64` | `optimized` | 45.15 us | 43.85 us | 190.03 us | 61.45 us | 1.36x | 1.40x | 0.32x |
| `varint_codec` | `idiomatic` | 1.115 ms | 1.289 ms | 1.285 ms | 1.657 ms | 1.49x | 1.29x | 1.29x |
| `varint_codec` | `optimized` | 771.03 us | 758.51 us | 758.79 us | 1.012 ms | 1.31x | 1.33x | 1.33x |
| `utf8_count` | `idiomatic` | 174.67 us | 194.44 us | 132.58 us | 301.44 us | 1.73x | 1.55x | 2.27x |
| `utf8_count` | `optimized` | 63.29 us | 68.04 us | 74.60 us | 34.24 us | 0.54x | 0.50x | 0.46x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 290.43 us | 297.26 us | 231.81 us | 427.74 us | 1.47x | 1.44x | 1.85x |
| `knapsack_dp` | `optimized` | 192.16 us | 186.76 us | 178.02 us | 72.79 us | 0.38x | 0.39x | 0.41x |
| `edit_distance` | `idiomatic` | 538.43 us | 632.77 us | 287.88 us | 454.15 us | 0.84x | 0.72x | 1.58x |
| `edit_distance` | `optimized` | 11.70 us | 12.65 us | 12.21 us | 14.49 us | 1.24x | 1.15x | 1.19x |
| `nqueens_bt` | `idiomatic` | 26.276 ms | 28.469 ms | 26.345 ms | 44.224 ms | 1.68x | 1.55x | 1.68x |
| `nqueens_bt` | `optimized` | 4.140 ms | 4.252 ms | 3.921 ms | 2.556 ms | 0.62x | 0.60x | 0.65x |
| `astar_grid` | `idiomatic` | 1.547 ms | 1.082 ms | 1.418 ms | 2.601 ms | 1.68x | 2.41x | 1.84x |
| `astar_grid` | `optimized` | 890.14 us | 873.24 us | 944.34 us | 918.39 us | 1.03x | 1.05x | 0.97x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
