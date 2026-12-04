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
| Clang C | 75 | 1.3192× | 15 |
| Rust | 75 | 1.3790× | 16 |
| Upstream Goose | 75 | 1.0789× | 29 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.96x | 1.22x | 1.32x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.92x | 1.01x | 1.52x |
| Best-Case Optimized | 36 | 1.00x | 0.99x | 1.51x | 1.13x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 1.71x | 1.26x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 0.96x | 1.26x | 1.74x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.04x | 1.25x | 1.60x |
| Sorting & Substring Search | 8 | 1.00x | 0.45x | 0.72x | 0.97x |
| Graph Algorithms | 6 | 1.00x | 0.68x | 0.81x | 1.12x |
| Standard Library & Data Structures | 9 | 1.00x | 1.44x | 1.41x | 1.51x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.02x | 1.69x | 1.57x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.13x | 1.43x | 1.20x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.03x | 0.92x | 1.02x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 525 ms / 48.7 KiB | 2368 ms / 1993.8 KiB | 498 ms / 94.9 KiB | 593 ms / 303.2 KiB |
| `02_int_crypto` | 489 ms / 32.6 KiB | 2258 ms / 1967.3 KiB | 517 ms / 94.7 KiB | 594 ms / 286.9 KiB |
| `03_parsing_codecs` | 424 ms / 33.0 KiB | 2192 ms / 1983.0 KiB | 706 ms / 99.0 KiB | 597 ms / 298.9 KiB |
| `04_sorting_search` | 437 ms / 41.0 KiB | 2185 ms / 1994.2 KiB | 501 ms / 91.2 KiB | 562 ms / 285.5 KiB |
| `05_graphs` | 207 ms / 33.2 KiB | 1841 ms / 1969.8 KiB | 434 ms / 90.6 KiB | 555 ms / 287.2 KiB |
| `06_stdlib_collections` | 466 ms / 41.2 KiB | 2350 ms / 2023.5 KiB | 667 ms / 99.0 KiB | 544 ms / 280.2 KiB |
| `07_numerical_linalg` | 450 ms / 49.0 KiB | 1918 ms / 1991.4 KiB | 374 ms / 86.7 KiB | 592 ms / 283.2 KiB |
| `08_codecs_hashing` | 198 ms / 24.7 KiB | 1917 ms / 1966.3 KiB | 326 ms / 86.5 KiB | 562 ms / 278.3 KiB |
| `09_dp_search` | 223 ms / 36.8 KiB | 1856 ms / 1975.4 KiB | 376 ms / 86.5 KiB | 549 ms / 281.4 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.326 ms | 1.715 ms | 2.305 ms | 3.135 ms | 2.36x | 1.83x | 1.36x |
| `nbody` | `optimized` | 1.987 ms | 2.116 ms | 2.339 ms | 3.180 ms | 1.60x | 1.50x | 1.36x |
| `mandelbrot` | `idiomatic` | 8.219 ms | 8.393 ms | 8.729 ms | 7.909 ms | 0.96x | 0.94x | 0.91x |
| `mandelbrot` | `optimized` | 576.23 us | 613.79 us | 1.358 ms | 374.28 us | 0.65x | 0.61x | 0.28x |
| `matmul` | `idiomatic` | 1.398 ms | 1.433 ms | 1.837 ms | 1.876 ms | 1.34x | 1.31x | 1.02x |
| `matmul` | `optimized` | 94.09 us | 139.11 us | 530.59 us | 121.00 us | 1.29x | 0.87x | 0.23x |
| `spectral_norm` | `idiomatic` | 5.804 ms | 3.888 ms | 6.536 ms | 6.286 ms | 1.08x | 1.62x | 0.96x |
| `spectral_norm` | `optimized` | 1.844 ms | 1.846 ms | 6.151 ms | 1.472 ms | 0.80x | 0.80x | 0.24x |
| `raytrace_spheres` | `idiomatic` | 465.08 us | 512.80 us | 605.74 us | 812.63 us | 1.75x | 1.58x | 1.34x |
| `raytrace_spheres` | `optimized` | 361.92 us | 435.57 us | 424.31 us | 579.58 us | 1.60x | 1.33x | 1.37x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 702.66 us | 757.92 us | 965.39 us | 1.762 ms | 2.51x | 2.33x | 1.83x |
| `sieve` | `optimized` | 466.73 us | 479.48 us | 503.32 us | 510.03 us | 1.09x | 1.06x | 1.01x |
| `sha256` | `idiomatic` | 678.12 us | 740.20 us | 647.87 us | 1.136 ms | 1.67x | 1.53x | 1.75x |
| `sha256` | `optimized` | 644.67 us | 642.42 us | 635.07 us | 950.09 us | 1.47x | 1.48x | 1.50x |
| `chacha20` | `idiomatic` | 1.238 ms | 1.239 ms | 1.510 ms | 4.611 ms | 3.72x | 3.72x | 3.05x |
| `chacha20` | `optimized` | 188.00 us | 172.02 us | 516.43 us | 402.26 us | 2.14x | 2.34x | 0.78x |
| `fft` | `idiomatic` | 120.83 us | 122.54 us | 135.31 us | 186.20 us | 1.54x | 1.52x | 1.38x |
| `fft` | `optimized` | 91.68 us | 59.57 us | 111.86 us | 92.13 us | 1.00x | 1.55x | 0.82x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 112.83 us | 58.96 us | 65.33 us | 147.41 us | 1.31x | 2.50x | 2.26x |
| `json_parse` | `optimized` | 57.11 us | 57.23 us | 94.24 us | 77.41 us | 1.36x | 1.35x | 0.82x |
| `csv_parse` | `idiomatic` | 407.79 us | 568.47 us | 377.32 us | 771.70 us | 1.89x | 1.36x | 2.05x |
| `csv_parse` | `optimized` | 266.52 us | 277.75 us | 460.20 us | 400.85 us | 1.50x | 1.44x | 0.87x |
| `base64` | `idiomatic` | 215.79 us | 256.86 us | 250.57 us | 411.21 us | 1.91x | 1.60x | 1.64x |
| `base64` | `optimized` | 195.05 us | 201.96 us | 361.31 us | 224.32 us | 1.15x | 1.11x | 0.62x |
| `lz_compress` | `idiomatic` | 182.97 us | 244.18 us | 249.10 us | 315.78 us | 1.73x | 1.29x | 1.27x |
| `lz_compress` | `optimized` | 169.72 us | 169.74 us | 261.62 us | 202.05 us | 1.19x | 1.19x | 0.77x |
| `expr_eval` | `idiomatic` | 256.16 us | 226.88 us | 316.62 us | 683.04 us | 2.67x | 3.01x | 2.16x |
| `expr_eval` | `optimized` | 238.69 us | 306.39 us | 264.26 us | 432.81 us | 1.81x | 1.41x | 1.64x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.221 ms | 895.89 us | 1.309 ms | 3.592 ms | 0.50x | 4.01x | 2.74x |
| `sort_u64` | `optimized` | 608.63 us | 622.14 us | 736.39 us | 849.97 us | 1.40x | 1.37x | 1.15x |
| `sort_u32` | `idiomatic` | 7.016 ms | 879.11 us | 1.288 ms | 3.569 ms | 0.51x | 4.06x | 2.77x |
| `sort_u32` | `optimized` | 281.16 us | 284.33 us | 342.60 us | 457.17 us | 1.63x | 1.61x | 1.33x |
| `binary_search` | `idiomatic` | 5.994 ms | 1.939 ms | 6.219 ms | 7.528 ms | 1.26x | 3.88x | 1.21x |
| `binary_search` | `optimized` | 6.111 ms | 1.822 ms | 1.935 ms | 1.714 ms | 0.28x | 0.94x | 0.89x |
| `string_search` | `idiomatic` | 2.576 ms | 2.918 ms | 2.292 ms | 4.647 ms | 1.80x | 1.59x | 2.03x |
| `string_search` | `optimized` | 363.03 us | 357.99 us | 1.876 ms | 773.40 us | 2.13x | 2.16x | 0.41x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 932.18 us | 719.43 us | 670.46 us | 1.074 ms | 1.15x | 1.49x | 1.60x |
| `dijkstra` | `optimized` | 357.24 us | 342.67 us | 377.65 us | 136.32 us | 0.38x | 0.40x | 0.36x |
| `kruskal_mst` | `idiomatic` | 4.494 ms | 648.41 us | 926.44 us | 2.840 ms | 0.63x | 4.38x | 3.07x |
| `kruskal_mst` | `optimized` | 186.19 us | 197.99 us | 208.71 us | 307.79 us | 1.65x | 1.55x | 1.47x |
| `graph_scc_bfs` | `idiomatic` | 270.21 us | 354.06 us | 423.90 us | 777.21 us | 2.88x | 2.20x | 1.83x |
| `graph_scc_bfs` | `optimized` | 379.03 us | 252.17 us | 388.38 us | 554.85 us | 1.46x | 2.20x | 1.43x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.649 ms | 4.864 ms | 2.158 ms | 4.097 ms | 1.55x | 0.84x | 1.90x |
| `hashmap_u64` | `optimized` | 933.67 us | 1.072 ms | 1.076 ms | 1.372 ms | 1.47x | 1.28x | 1.28x |
| `hashmap_str` | `idiomatic` | 305.76 us | 1.205 ms | 321.02 us | 1.147 ms | 3.75x | 0.95x | 3.57x |
| `hashmap_str` | `optimized` | 121.72 us | 138.24 us | 246.66 us | 92.47 us | 0.76x | 0.67x | 0.37x |
| `btree_ordered` | `stdlib` | 3.982 ms | 3.982 ms | 4.142 ms | 4.929 ms | 1.24x | 1.24x | 1.19x |
| `bitset_ops` | `idiomatic` | 897.97 us | 922.03 us | 4.353 ms | 1.650 ms | 1.84x | 1.79x | 0.38x |
| `bitset_ops` | `optimized` | 169.46 us | 197.96 us | 404.64 us | 233.19 us | 1.38x | 1.18x | 0.58x |
| `lru_cache` | `stdlib` | 625.54 us | 2.281 ms | 917.77 us | 1.825 ms | 2.92x | 0.80x | 1.99x |
| `fenwick_tree` | `stdlib` | 3.944 ms | 2.498 ms | 2.482 ms | 2.797 ms | 0.71x | 1.12x | 1.13x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 109.67 us | 101.74 us | 205.39 us | 144.56 us | 1.32x | 1.42x | 0.70x |
| `lu_solve` | `optimized` | 84.79 us | 78.23 us | 189.26 us | 143.01 us | 1.69x | 1.83x | 0.76x |
| `conv2d_blur` | `idiomatic` | 255.44 us | 260.30 us | 573.03 us | 308.12 us | 1.21x | 1.18x | 0.54x |
| `conv2d_blur` | `optimized` | 103.84 us | 102.95 us | 195.66 us | 200.08 us | 1.93x | 1.94x | 1.02x |
| `prefix_hist` | `idiomatic` | 115.84 us | 177.30 us | 136.18 us | 313.06 us | 2.70x | 1.77x | 2.30x |
| `prefix_hist` | `optimized` | 82.50 us | 87.28 us | 89.73 us | 166.66 us | 2.02x | 1.91x | 1.86x |
| `monte_carlo_pi` | `idiomatic` | 3.544 ms | 2.714 ms | 3.807 ms | 4.001 ms | 1.13x | 1.47x | 1.05x |
| `monte_carlo_pi` | `optimized` | 867.50 us | 931.98 us | 2.363 ms | 1.024 ms | 1.18x | 1.10x | 0.43x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.662 ms | 1.742 ms | 1.812 ms | 1.685 ms | 1.01x | 0.97x | 0.93x |
| `crc32` | `optimized` | 535.14 us | 554.83 us | 615.30 us | 338.18 us | 0.63x | 0.61x | 0.55x |
| `xxhash64` | `idiomatic` | 136.64 us | 220.11 us | 356.62 us | 307.49 us | 2.25x | 1.40x | 0.86x |
| `xxhash64` | `optimized` | 41.08 us | 41.74 us | 182.03 us | 58.33 us | 1.42x | 1.40x | 0.32x |
| `varint_codec` | `idiomatic` | 1.035 ms | 1.200 ms | 1.284 ms | 1.587 ms | 1.53x | 1.32x | 1.24x |
| `varint_codec` | `optimized` | 739.89 us | 707.35 us | 746.95 us | 958.97 us | 1.30x | 1.36x | 1.28x |
| `utf8_count` | `idiomatic` | 158.18 us | 173.80 us | 125.55 us | 283.99 us | 1.80x | 1.63x | 2.26x |
| `utf8_count` | `optimized` | 55.85 us | 66.63 us | 68.87 us | 33.11 us | 0.59x | 0.50x | 0.48x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 269.64 us | 293.53 us | 221.00 us | 408.98 us | 1.52x | 1.39x | 1.85x |
| `knapsack_dp` | `optimized` | 177.39 us | 183.91 us | 168.79 us | 66.12 us | 0.37x | 0.36x | 0.39x |
| `edit_distance` | `idiomatic` | 504.28 us | 622.69 us | 324.88 us | 429.21 us | 0.85x | 0.69x | 1.32x |
| `edit_distance` | `optimized` | 10.80 us | 12.45 us | 11.41 us | 13.42 us | 1.24x | 1.08x | 1.18x |
| `nqueens_bt` | `idiomatic` | 24.224 ms | 27.275 ms | 24.562 ms | 41.689 ms | 1.72x | 1.53x | 1.70x |
| `nqueens_bt` | `optimized` | 3.881 ms | 4.033 ms | 3.684 ms | 2.410 ms | 0.62x | 0.60x | 0.65x |
| `astar_grid` | `idiomatic` | 1.427 ms | 1.037 ms | 1.345 ms | 2.479 ms | 1.74x | 2.39x | 1.84x |
| `astar_grid` | `optimized` | 866.37 us | 818.38 us | 892.49 us | 886.83 us | 1.02x | 1.08x | 0.99x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
