# Dewdrop vs C vs Rust vs Goose — Comprehensive Benchmark Results

## Environment & Compiler Configuration

- **CPU**: `AMD Ryzen 7 8845HS w/ Radeon 780M Graphics`
- **C**: `clang version 23.1.3` (`-O3 -march=native -lm`)
- **Rust**: `rustc 1.99.0 (b940084d7 2026-09-28)` (`-C opt-level=3 -C target-cpu=native -C lto=fat -C codegen-units=1`)
- **Goose**: `goose v2026.4 (runtime dce889723a23)` (`goose build -O2`, upstream release)
- **Dewdrop**: Self-hosted `build/dewdrop-dew -Dtarget=x86_64-v3` (direct-to-SSA ELF64, static zero-libc Linux binary)

All benchmark processes ran on logical CPU 4. The starting language rotated by suite and round. Each case reports the median of three run medians, each from 15 calibrated samples. All 75 case checksums matched across all four languages in every round.

| Timing round | Dew / C | Dew / Rust | Dew / upstream Goose |
| --- | ---: | ---: | ---: |
| 1 | 1.2629× | 1.3128× | 1.0065× |
| 2 | 1.2528× | 1.3170× | 1.0236× |
| 3 | 1.2561× | 1.3186× | 1.0243× |
| Per-case median of three | 1.2575× | 1.3171× | 1.0245× |

## Paired checkpoint measurements

The Dew comparison ran checkpoint `e32f780b` and the candidate consecutively on CPU 4, alternating their order. Each row uses the median of three run medians. Across all 75 cases, the candidate took 1.0024× the previous Dew runtime.

| Case | Previous (ns) | Current (ns) | Current / previous |
| --- | ---: | ---: | ---: |
| Dew optimized SCC and BFS | 585,548 | 548,684 | 0.9370× |
| Dew standard-library LRU | 1,839,558 | 1,703,283 | 0.9259× |
| C LRU reference | 600,899 | 569,866 | 0.9484× |

The C LRU now marks empty buckets in the node-index array so key zero is valid. The C row compares both executables on the same generated operations.

## Dew runtime against each competitor

Ratios use per-call medians. A ratio below 1 means Dew was faster. Each case has equal weight in the geometric mean.

| Competitor | Cases | Dew / competitor | Dew wins |
| --- | ---: | ---: | ---: |
| Clang C | 75 | 1.2575× | 15 |
| Rust | 75 | 1.3171× | 15 |
| Upstream Goose | 75 | 1.0245× | 30 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.95x | 1.23x | 1.26x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.92x | 1.00x | 1.40x |
| Best-Case Optimized | 36 | 1.00x | 1.00x | 1.53x | 1.12x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 1.64x | 1.21x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.01x | 1.34x | 1.52x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.03x | 1.29x | 1.58x |
| Sorting & Substring Search | 8 | 1.00x | 0.46x | 0.73x | 0.86x |
| Graph Algorithms | 6 | 1.00x | 0.70x | 0.85x | 1.08x |
| Standard Library & Data Structures | 9 | 1.00x | 1.36x | 1.40x | 1.51x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.02x | 1.70x | 1.51x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.12x | 1.38x | 1.18x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.01x | 0.91x | 0.99x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 490 ms / 48.7 KiB | 2100 ms / 1993.8 KiB | 541 ms / 94.9 KiB | 672 ms / 305.6 KiB |
| `02_int_crypto` | 504 ms / 32.6 KiB | 1951 ms / 1967.3 KiB | 470 ms / 94.7 KiB | 558 ms / 290.0 KiB |
| `03_parsing_codecs` | 431 ms / 33.0 KiB | 2018 ms / 1983.0 KiB | 656 ms / 99.0 KiB | 574 ms / 303.5 KiB |
| `04_sorting_search` | 396 ms / 41.0 KiB | 1955 ms / 1994.2 KiB | 476 ms / 91.2 KiB | 549 ms / 289.1 KiB |
| `05_graphs` | 206 ms / 33.2 KiB | 1769 ms / 1969.8 KiB | 430 ms / 90.6 KiB | 559 ms / 291.3 KiB |
| `06_stdlib_collections` | 469 ms / 41.2 KiB | 2150 ms / 2023.5 KiB | 652 ms / 99.0 KiB | 586 ms / 282.9 KiB |
| `07_numerical_linalg` | 446 ms / 49.0 KiB | 1909 ms / 1991.4 KiB | 374 ms / 86.7 KiB | 556 ms / 285.8 KiB |
| `08_codecs_hashing` | 176 ms / 24.7 KiB | 1801 ms / 1966.3 KiB | 329 ms / 86.5 KiB | 551 ms / 280.9 KiB |
| `09_dp_search` | 222 ms / 36.8 KiB | 1799 ms / 1975.4 KiB | 371 ms / 86.5 KiB | 555 ms / 283.2 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.353 ms | 1.758 ms | 2.333 ms | 3.140 ms | 2.32x | 1.79x | 1.35x |
| `nbody` | `optimized` | 2.072 ms | 2.177 ms | 2.375 ms | 3.192 ms | 1.54x | 1.47x | 1.34x |
| `mandelbrot` | `idiomatic` | 8.757 ms | 8.519 ms | 8.675 ms | 7.880 ms | 0.90x | 0.92x | 0.91x |
| `mandelbrot` | `optimized` | 615.55 us | 625.88 us | 1.374 ms | 373.34 us | 0.61x | 0.60x | 0.27x |
| `matmul` | `idiomatic` | 1.449 ms | 1.477 ms | 1.552 ms | 1.675 ms | 1.16x | 1.13x | 1.08x |
| `matmul` | `optimized` | 96.20 us | 143.08 us | 537.90 us | 124.71 us | 1.30x | 0.87x | 0.23x |
| `spectral_norm` | `idiomatic` | 5.958 ms | 3.964 ms | 6.515 ms | 6.313 ms | 1.06x | 1.59x | 0.97x |
| `spectral_norm` | `optimized` | 1.903 ms | 1.885 ms | 6.310 ms | 1.483 ms | 0.78x | 0.79x | 0.24x |
| `raytrace_spheres` | `idiomatic` | 474.77 us | 532.41 us | 601.34 us | 813.29 us | 1.71x | 1.53x | 1.35x |
| `raytrace_spheres` | `optimized` | 361.40 us | 416.40 us | 423.72 us | 579.53 us | 1.60x | 1.39x | 1.37x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 655.46 us | 690.22 us | 996.15 us | 1.404 ms | 2.14x | 2.03x | 1.41x |
| `sieve` | `optimized` | 451.23 us | 467.29 us | 514.20 us | 499.57 us | 1.11x | 1.07x | 0.97x |
| `sha256` | `idiomatic` | 649.76 us | 733.88 us | 650.32 us | 1.124 ms | 1.73x | 1.53x | 1.73x |
| `sha256` | `optimized` | 609.14 us | 648.89 us | 636.38 us | 911.91 us | 1.50x | 1.41x | 1.43x |
| `chacha20` | `idiomatic` | 1.175 ms | 1.275 ms | 1.484 ms | 1.815 ms | 1.54x | 1.42x | 1.22x |
| `chacha20` | `optimized` | 176.81 us | 177.18 us | 519.20 us | 344.79 us | 1.95x | 1.95x | 0.66x |
| `fft` | `idiomatic` | 121.19 us | 126.67 us | 142.17 us | 176.63 us | 1.46x | 1.39x | 1.24x |
| `fft` | `optimized` | 85.69 us | 62.95 us | 114.48 us | 90.26 us | 1.05x | 1.43x | 0.79x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 109.32 us | 58.32 us | 68.32 us | 123.28 us | 1.13x | 2.11x | 1.80x |
| `json_parse` | `optimized` | 56.79 us | 55.84 us | 96.73 us | 80.49 us | 1.42x | 1.44x | 0.83x |
| `csv_parse` | `idiomatic` | 422.72 us | 559.57 us | 383.89 us | 702.45 us | 1.66x | 1.26x | 1.83x |
| `csv_parse` | `optimized` | 262.37 us | 272.67 us | 470.44 us | 413.59 us | 1.58x | 1.52x | 0.88x |
| `base64` | `idiomatic` | 214.96 us | 251.80 us | 255.48 us | 424.94 us | 1.98x | 1.69x | 1.66x |
| `base64` | `optimized` | 193.65 us | 200.87 us | 373.20 us | 234.41 us | 1.21x | 1.17x | 0.63x |
| `lz_compress` | `idiomatic` | 185.88 us | 240.53 us | 256.07 us | 329.53 us | 1.77x | 1.37x | 1.29x |
| `lz_compress` | `optimized` | 170.07 us | 171.09 us | 266.94 us | 205.97 us | 1.21x | 1.20x | 0.77x |
| `expr_eval` | `idiomatic` | 252.67 us | 233.60 us | 324.20 us | 639.49 us | 2.53x | 2.74x | 1.97x |
| `expr_eval` | `optimized` | 237.01 us | 296.61 us | 269.49 us | 422.86 us | 1.78x | 1.43x | 1.57x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.329 ms | 924.79 us | 1.324 ms | 2.485 ms | 0.34x | 2.69x | 1.88x |
| `sort_u64` | `optimized` | 608.52 us | 634.33 us | 747.16 us | 869.37 us | 1.43x | 1.37x | 1.16x |
| `sort_u32` | `idiomatic` | 7.192 ms | 902.44 us | 1.302 ms | 2.408 ms | 0.33x | 2.67x | 1.85x |
| `sort_u32` | `optimized` | 288.12 us | 286.69 us | 343.62 us | 438.46 us | 1.52x | 1.53x | 1.28x |
| `binary_search` | `idiomatic` | 5.917 ms | 1.893 ms | 6.238 ms | 7.251 ms | 1.23x | 3.83x | 1.16x |
| `binary_search` | `optimized` | 5.930 ms | 1.889 ms | 1.936 ms | 1.627 ms | 0.27x | 0.86x | 0.84x |
| `string_search` | `idiomatic` | 2.611 ms | 3.003 ms | 2.350 ms | 4.418 ms | 1.69x | 1.47x | 1.88x |
| `string_search` | `optimized` | 366.51 us | 392.53 us | 1.906 ms | 745.63 us | 2.03x | 1.90x | 0.39x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 895.41 us | 694.62 us | 679.35 us | 1.111 ms | 1.24x | 1.60x | 1.64x |
| `dijkstra` | `optimized` | 345.89 us | 346.16 us | 382.39 us | 144.71 us | 0.42x | 0.42x | 0.38x |
| `kruskal_mst` | `idiomatic` | 4.342 ms | 660.75 us | 937.12 us | 2.092 ms | 0.48x | 3.17x | 2.23x |
| `kruskal_mst` | `optimized` | 181.78 us | 202.13 us | 218.08 us | 311.48 us | 1.71x | 1.54x | 1.43x |
| `graph_scc_bfs` | `idiomatic` | 269.56 us | 347.70 us | 431.60 us | 675.04 us | 2.50x | 1.94x | 1.56x |
| `graph_scc_bfs` | `optimized` | 367.49 us | 259.51 us | 390.48 us | 548.68 us | 1.49x | 2.11x | 1.41x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.723 ms | 4.473 ms | 2.127 ms | 3.816 ms | 1.40x | 0.85x | 1.79x |
| `hashmap_u64` | `optimized` | 957.16 us | 1.056 ms | 1.040 ms | 1.288 ms | 1.35x | 1.22x | 1.24x |
| `hashmap_str` | `idiomatic` | 314.75 us | 1.241 ms | 303.75 us | 1.106 ms | 3.51x | 0.89x | 3.64x |
| `hashmap_str` | `optimized` | 120.33 us | 125.73 us | 236.19 us | 91.20 us | 0.76x | 0.73x | 0.39x |
| `btree_ordered` | `stdlib` | 3.859 ms | 3.498 ms | 3.960 ms | 4.881 ms | 1.26x | 1.40x | 1.23x |
| `bitset_ops` | `idiomatic` | 861.18 us | 918.38 us | 4.233 ms | 1.642 ms | 1.91x | 1.79x | 0.39x |
| `bitset_ops` | `optimized` | 162.59 us | 169.19 us | 390.56 us | 223.22 us | 1.37x | 1.32x | 0.57x |
| `lru_cache` | `stdlib` | 569.87 us | 1.845 ms | 908.30 us | 1.703 ms | 2.99x | 0.92x | 1.88x |
| `fenwick_tree` | `stdlib` | 3.563 ms | 2.328 ms | 2.342 ms | 2.843 ms | 0.80x | 1.22x | 1.21x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 106.66 us | 101.31 us | 203.99 us | 155.25 us | 1.46x | 1.53x | 0.76x |
| `lu_solve` | `optimized` | 82.94 us | 78.10 us | 188.40 us | 145.99 us | 1.76x | 1.87x | 0.77x |
| `conv2d_blur` | `idiomatic` | 254.39 us | 255.01 us | 566.33 us | 312.58 us | 1.23x | 1.23x | 0.55x |
| `conv2d_blur` | `optimized` | 102.15 us | 103.30 us | 194.16 us | 152.40 us | 1.49x | 1.48x | 0.78x |
| `prefix_hist` | `idiomatic` | 115.07 us | 175.10 us | 136.18 us | 269.29 us | 2.34x | 1.54x | 1.98x |
| `prefix_hist` | `optimized` | 82.59 us | 86.32 us | 88.62 us | 140.63 us | 1.70x | 1.63x | 1.59x |
| `monte_carlo_pi` | `idiomatic` | 3.510 ms | 2.601 ms | 3.784 ms | 4.111 ms | 1.17x | 1.58x | 1.09x |
| `monte_carlo_pi` | `optimized` | 846.07 us | 910.77 us | 2.346 ms | 1.050 ms | 1.24x | 1.15x | 0.45x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.680 ms | 1.680 ms | 1.688 ms | 1.704 ms | 1.01x | 1.01x | 1.01x |
| `crc32` | `optimized` | 540.52 us | 554.43 us | 579.85 us | 339.06 us | 0.63x | 0.61x | 0.58x |
| `xxhash64` | `idiomatic` | 137.69 us | 224.28 us | 341.08 us | 312.06 us | 2.27x | 1.39x | 0.91x |
| `xxhash64` | `optimized` | 41.51 us | 41.40 us | 181.09 us | 59.43 us | 1.43x | 1.44x | 0.33x |
| `varint_codec` | `idiomatic` | 1.053 ms | 1.242 ms | 1.228 ms | 1.598 ms | 1.52x | 1.29x | 1.30x |
| `varint_codec` | `optimized` | 741.21 us | 723.09 us | 721.00 us | 969.23 us | 1.31x | 1.34x | 1.34x |
| `utf8_count` | `idiomatic` | 157.45 us | 183.71 us | 125.52 us | 233.78 us | 1.48x | 1.27x | 1.86x |
| `utf8_count` | `optimized` | 55.52 us | 63.43 us | 70.00 us | 33.19 us | 0.60x | 0.52x | 0.47x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 276.50 us | 289.67 us | 224.97 us | 413.12 us | 1.49x | 1.43x | 1.84x |
| `knapsack_dp` | `optimized` | 181.19 us | 181.55 us | 176.86 us | 68.70 us | 0.38x | 0.38x | 0.39x |
| `edit_distance` | `idiomatic` | 517.32 us | 609.28 us | 279.72 us | 435.17 us | 0.84x | 0.71x | 1.56x |
| `edit_distance` | `optimized` | 11.06 us | 12.05 us | 11.86 us | 13.99 us | 1.26x | 1.16x | 1.18x |
| `nqueens_bt` | `idiomatic` | 25.173 ms | 27.417 ms | 25.534 ms | 44.847 ms | 1.78x | 1.64x | 1.76x |
| `nqueens_bt` | `optimized` | 3.948 ms | 4.117 ms | 3.840 ms | 2.384 ms | 0.60x | 0.58x | 0.62x |
| `astar_grid` | `idiomatic` | 1.472 ms | 1.049 ms | 1.403 ms | 1.890 ms | 1.28x | 1.80x | 1.35x |
| `astar_grid` | `optimized` | 849.95 us | 835.88 us | 928.20 us | 905.55 us | 1.07x | 1.08x | 0.98x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
