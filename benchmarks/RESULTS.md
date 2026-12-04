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
| Clang C | 75 | 1.3152× | 15 |
| Rust | 75 | 1.3737× | 14 |
| Upstream Goose | 75 | 1.0721× | 30 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.96x | 1.23x | 1.32x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.92x | 1.00x | 1.51x |
| Best-Case Optimized | 36 | 1.00x | 1.00x | 1.52x | 1.13x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 1.61x | 1.23x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.02x | 1.34x | 1.60x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.05x | 1.30x | 1.64x |
| Sorting & Substring Search | 8 | 1.00x | 0.46x | 0.73x | 0.95x |
| Graph Algorithms | 6 | 1.00x | 0.70x | 0.86x | 1.17x |
| Standard Library & Data Structures | 9 | 1.00x | 1.33x | 1.39x | 1.55x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.01x | 1.71x | 1.65x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.13x | 1.39x | 1.20x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.02x | 0.90x | 0.99x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 428 ms / 48.7 KiB | 2015 ms / 1993.8 KiB | 494 ms / 94.9 KiB | 620 ms / 305.9 KiB |
| `02_int_crypto` | 515 ms / 32.6 KiB | 2163 ms / 1967.3 KiB | 513 ms / 94.7 KiB | 604 ms / 287.5 KiB |
| `03_parsing_codecs` | 437 ms / 33.0 KiB | 2176 ms / 1983.0 KiB | 716 ms / 99.0 KiB | 599 ms / 299.5 KiB |
| `04_sorting_search` | 441 ms / 41.0 KiB | 2183 ms / 1994.2 KiB | 523 ms / 91.2 KiB | 600 ms / 286.1 KiB |
| `05_graphs` | 226 ms / 33.2 KiB | 1991 ms / 1969.8 KiB | 463 ms / 90.6 KiB | 606 ms / 287.8 KiB |
| `06_stdlib_collections` | 499 ms / 41.2 KiB | 2430 ms / 2023.5 KiB | 692 ms / 99.0 KiB | 605 ms / 280.8 KiB |
| `07_numerical_linalg` | 489 ms / 49.0 KiB | 2132 ms / 1991.4 KiB | 410 ms / 86.7 KiB | 608 ms / 283.9 KiB |
| `08_codecs_hashing` | 199 ms / 24.7 KiB | 2014 ms / 1966.3 KiB | 351 ms / 86.5 KiB | 601 ms / 278.8 KiB |
| `09_dp_search` | 246 ms / 36.8 KiB | 2027 ms / 1975.4 KiB | 414 ms / 86.5 KiB | 606 ms / 282.0 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.401 ms | 1.832 ms | 2.367 ms | 3.861 ms | 2.76x | 2.11x | 1.63x |
| `nbody` | `optimized` | 2.113 ms | 2.259 ms | 2.379 ms | 3.253 ms | 1.54x | 1.44x | 1.37x |
| `mandelbrot` | `idiomatic` | 8.676 ms | 8.949 ms | 9.043 ms | 8.141 ms | 0.94x | 0.91x | 0.90x |
| `mandelbrot` | `optimized` | 639.28 us | 654.87 us | 1.367 ms | 383.02 us | 0.60x | 0.58x | 0.28x |
| `matmul` | `idiomatic` | 1.572 ms | 1.512 ms | 1.576 ms | 1.841 ms | 1.17x | 1.22x | 1.17x |
| `matmul` | `optimized` | 98.57 us | 146.42 us | 534.76 us | 127.06 us | 1.29x | 0.87x | 0.24x |
| `spectral_norm` | `idiomatic` | 6.167 ms | 4.110 ms | 6.648 ms | 6.418 ms | 1.04x | 1.56x | 0.97x |
| `spectral_norm` | `optimized` | 1.976 ms | 1.932 ms | 6.470 ms | 1.514 ms | 0.77x | 0.78x | 0.23x |
| `raytrace_spheres` | `idiomatic` | 491.31 us | 535.99 us | 624.20 us | 828.93 us | 1.69x | 1.55x | 1.33x |
| `raytrace_spheres` | `optimized` | 375.66 us | 432.52 us | 434.42 us | 597.35 us | 1.59x | 1.38x | 1.38x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 659.81 us | 698.21 us | 1.035 ms | 1.730 ms | 2.62x | 2.48x | 1.67x |
| `sieve` | `optimized` | 465.22 us | 482.05 us | 527.17 us | 508.38 us | 1.09x | 1.05x | 0.96x |
| `sha256` | `idiomatic` | 651.89 us | 760.53 us | 656.09 us | 1.137 ms | 1.74x | 1.50x | 1.73x |
| `sha256` | `optimized` | 624.70 us | 664.93 us | 651.56 us | 924.63 us | 1.48x | 1.39x | 1.42x |
| `chacha20` | `idiomatic` | 1.207 ms | 1.314 ms | 1.519 ms | 2.383 ms | 1.97x | 1.81x | 1.57x |
| `chacha20` | `optimized` | 181.94 us | 181.72 us | 527.83 us | 358.60 us | 1.97x | 1.97x | 0.68x |
| `fft` | `idiomatic` | 121.99 us | 130.02 us | 141.02 us | 178.16 us | 1.46x | 1.37x | 1.26x |
| `fft` | `optimized` | 88.43 us | 65.34 us | 116.57 us | 90.45 us | 1.02x | 1.38x | 0.78x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 113.26 us | 64.40 us | 71.83 us | 153.13 us | 1.35x | 2.38x | 2.13x |
| `json_parse` | `optimized` | 58.32 us | 57.57 us | 99.81 us | 81.30 us | 1.39x | 1.41x | 0.81x |
| `csv_parse` | `idiomatic` | 418.56 us | 592.58 us | 390.79 us | 812.34 us | 1.94x | 1.37x | 2.08x |
| `csv_parse` | `optimized` | 268.68 us | 278.62 us | 482.76 us | 421.94 us | 1.57x | 1.51x | 0.87x |
| `base64` | `idiomatic` | 219.84 us | 259.41 us | 263.07 us | 425.52 us | 1.94x | 1.64x | 1.62x |
| `base64` | `optimized` | 198.77 us | 206.59 us | 386.13 us | 238.08 us | 1.20x | 1.15x | 0.62x |
| `lz_compress` | `idiomatic` | 186.79 us | 248.59 us | 264.58 us | 329.16 us | 1.76x | 1.32x | 1.24x |
| `lz_compress` | `optimized` | 174.55 us | 180.76 us | 275.32 us | 208.63 us | 1.20x | 1.15x | 0.76x |
| `expr_eval` | `idiomatic` | 258.50 us | 237.01 us | 329.28 us | 718.51 us | 2.78x | 3.03x | 2.18x |
| `expr_eval` | `optimized` | 246.28 us | 306.90 us | 281.04 us | 433.85 us | 1.76x | 1.41x | 1.54x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.546 ms | 944.73 us | 1.355 ms | 3.729 ms | 0.49x | 3.95x | 2.75x |
| `sort_u64` | `optimized` | 613.23 us | 662.67 us | 764.27 us | 885.98 us | 1.44x | 1.34x | 1.16x |
| `sort_u32` | `idiomatic` | 7.410 ms | 918.16 us | 1.336 ms | 3.720 ms | 0.50x | 4.05x | 2.79x |
| `sort_u32` | `optimized` | 298.71 us | 296.40 us | 352.33 us | 445.24 us | 1.49x | 1.50x | 1.26x |
| `binary_search` | `idiomatic` | 6.107 ms | 2.045 ms | 6.431 ms | 7.341 ms | 1.20x | 3.59x | 1.14x |
| `binary_search` | `optimized` | 6.153 ms | 2.034 ms | 2.026 ms | 1.904 ms | 0.31x | 0.94x | 0.94x |
| `string_search` | `idiomatic` | 2.678 ms | 3.045 ms | 2.406 ms | 4.576 ms | 1.71x | 1.50x | 1.90x |
| `string_search` | `optimized` | 365.10 us | 368.21 us | 1.984 ms | 732.91 us | 2.01x | 1.99x | 0.37x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 916.43 us | 714.88 us | 691.98 us | 1.132 ms | 1.23x | 1.58x | 1.64x |
| `dijkstra` | `optimized` | 351.57 us | 352.79 us | 393.46 us | 139.30 us | 0.40x | 0.39x | 0.35x |
| `kruskal_mst` | `idiomatic` | 4.449 ms | 675.94 us | 970.88 us | 2.891 ms | 0.65x | 4.28x | 2.98x |
| `kruskal_mst` | `optimized` | 184.16 us | 209.44 us | 227.29 us | 315.04 us | 1.71x | 1.50x | 1.39x |
| `graph_scc_bfs` | `idiomatic` | 271.73 us | 361.84 us | 443.19 us | 827.62 us | 3.05x | 2.29x | 1.87x |
| `graph_scc_bfs` | `optimized` | 378.48 us | 256.09 us | 401.78 us | 571.83 us | 1.51x | 2.23x | 1.42x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.927 ms | 4.705 ms | 2.193 ms | 3.915 ms | 1.34x | 0.83x | 1.79x |
| `hashmap_u64` | `optimized` | 975.49 us | 1.080 ms | 1.074 ms | 1.344 ms | 1.38x | 1.25x | 1.25x |
| `hashmap_str` | `idiomatic` | 315.67 us | 1.243 ms | 318.25 us | 1.200 ms | 3.80x | 0.97x | 3.77x |
| `hashmap_str` | `optimized` | 121.06 us | 118.02 us | 239.65 us | 94.21 us | 0.78x | 0.80x | 0.39x |
| `btree_ordered` | `stdlib` | 3.958 ms | 3.589 ms | 4.065 ms | 5.109 ms | 1.29x | 1.42x | 1.26x |
| `bitset_ops` | `idiomatic` | 886.52 us | 917.43 us | 4.391 ms | 1.682 ms | 1.90x | 1.83x | 0.38x |
| `bitset_ops` | `optimized` | 164.89 us | 172.65 us | 398.76 us | 267.30 us | 1.62x | 1.55x | 0.67x |
| `lru_cache` | `stdlib` | 619.93 us | 1.844 ms | 911.68 us | 1.852 ms | 2.99x | 1.00x | 2.03x |
| `fenwick_tree` | `stdlib` | 3.622 ms | 2.395 ms | 2.402 ms | 2.844 ms | 0.79x | 1.19x | 1.18x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 107.55 us | 102.41 us | 210.10 us | 156.63 us | 1.46x | 1.53x | 0.75x |
| `lu_solve` | `optimized` | 83.38 us | 78.35 us | 189.61 us | 148.76 us | 1.78x | 1.90x | 0.78x |
| `conv2d_blur` | `idiomatic` | 260.50 us | 263.33 us | 589.21 us | 320.15 us | 1.23x | 1.22x | 0.54x |
| `conv2d_blur` | `optimized` | 104.03 us | 102.31 us | 200.14 us | 156.65 us | 1.51x | 1.53x | 0.78x |
| `prefix_hist` | `idiomatic` | 117.67 us | 176.94 us | 136.90 us | 424.21 us | 3.61x | 2.40x | 3.10x |
| `prefix_hist` | `optimized` | 82.76 us | 87.56 us | 90.13 us | 177.89 us | 2.15x | 2.03x | 1.97x |
| `monte_carlo_pi` | `idiomatic` | 3.619 ms | 2.688 ms | 3.919 ms | 4.213 ms | 1.16x | 1.57x | 1.08x |
| `monte_carlo_pi` | `optimized` | 874.00 us | 931.99 us | 2.420 ms | 1.083 ms | 1.24x | 1.16x | 0.45x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.750 ms | 1.754 ms | 1.765 ms | 1.781 ms | 1.02x | 1.02x | 1.01x |
| `crc32` | `optimized` | 560.59 us | 578.20 us | 601.57 us | 347.67 us | 0.62x | 0.60x | 0.58x |
| `xxhash64` | `idiomatic` | 140.19 us | 230.89 us | 352.63 us | 321.79 us | 2.30x | 1.39x | 0.91x |
| `xxhash64` | `optimized` | 42.76 us | 43.03 us | 185.34 us | 60.73 us | 1.42x | 1.41x | 0.33x |
| `varint_codec` | `idiomatic` | 1.072 ms | 1.258 ms | 1.252 ms | 1.590 ms | 1.48x | 1.26x | 1.27x |
| `varint_codec` | `optimized` | 750.15 us | 743.96 us | 742.91 us | 1.003 ms | 1.34x | 1.35x | 1.35x |
| `utf8_count` | `idiomatic` | 159.80 us | 189.28 us | 128.14 us | 283.96 us | 1.78x | 1.50x | 2.22x |
| `utf8_count` | `optimized` | 57.17 us | 65.50 us | 71.82 us | 33.97 us | 0.59x | 0.52x | 0.47x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 280.97 us | 328.35 us | 229.48 us | 422.48 us | 1.50x | 1.29x | 1.84x |
| `knapsack_dp` | `optimized` | 185.09 us | 184.96 us | 178.31 us | 68.42 us | 0.37x | 0.37x | 0.38x |
| `edit_distance` | `idiomatic` | 530.52 us | 626.88 us | 286.25 us | 420.95 us | 0.79x | 0.67x | 1.47x |
| `edit_distance` | `optimized` | 11.61 us | 12.44 us | 12.18 us | 14.28 us | 1.23x | 1.15x | 1.17x |
| `nqueens_bt` | `idiomatic` | 25.853 ms | 28.203 ms | 26.023 ms | 40.812 ms | 1.58x | 1.45x | 1.57x |
| `nqueens_bt` | `optimized` | 4.053 ms | 4.197 ms | 3.859 ms | 2.464 ms | 0.61x | 0.59x | 0.64x |
| `astar_grid` | `idiomatic` | 1.503 ms | 1.072 ms | 1.388 ms | 2.521 ms | 1.68x | 2.35x | 1.82x |
| `astar_grid` | `optimized` | 877.90 us | 851.30 us | 932.63 us | 925.06 us | 1.05x | 1.09x | 0.99x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
