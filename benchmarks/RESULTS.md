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
| Clang C | 75 | 1.2854× | 16 |
| Rust | 75 | 1.3369× | 16 |
| Upstream Goose | 75 | 1.0340× | 32 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.96x | 1.24x | 1.29x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.93x | 1.02x | 1.43x |
| Best-Case Optimized | 36 | 1.00x | 1.00x | 1.54x | 1.15x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.06x | 1.64x | 1.22x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.02x | 1.32x | 1.60x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.02x | 1.29x | 1.64x |
| Sorting & Substring Search | 8 | 1.00x | 0.47x | 0.73x | 0.85x |
| Graph Algorithms | 6 | 1.00x | 0.74x | 0.87x | 1.13x |
| Standard Library & Data Structures | 9 | 1.00x | 1.39x | 1.57x | 1.57x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.02x | 1.73x | 1.58x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.11x | 1.38x | 1.18x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.02x | 0.88x | 0.96x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 532 ms / 48.7 KiB | 2592 ms / 1993.8 KiB | 631 ms / 94.9 KiB | 736 ms / 304.9 KiB |
| `02_int_crypto` | 557 ms / 32.6 KiB | 2364 ms / 1967.3 KiB | 503 ms / 94.7 KiB | 616 ms / 288.9 KiB |
| `03_parsing_codecs` | 450 ms / 33.0 KiB | 2305 ms / 1983.0 KiB | 733 ms / 99.0 KiB | 620 ms / 302.8 KiB |
| `04_sorting_search` | 458 ms / 41.0 KiB | 2477 ms / 1994.2 KiB | 554 ms / 91.2 KiB | 585 ms / 288.5 KiB |
| `05_graphs` | 239 ms / 33.2 KiB | 2207 ms / 1969.8 KiB | 500 ms / 90.6 KiB | 632 ms / 289.5 KiB |
| `06_stdlib_collections` | 535 ms / 41.2 KiB | 2599 ms / 2023.5 KiB | 702 ms / 99.0 KiB | 584 ms / 282.2 KiB |
| `07_numerical_linalg` | 513 ms / 49.0 KiB | 2217 ms / 1991.4 KiB | 405 ms / 86.7 KiB | 612 ms / 285.1 KiB |
| `08_codecs_hashing` | 195 ms / 24.7 KiB | 2114 ms / 1966.3 KiB | 366 ms / 86.5 KiB | 611 ms / 280.1 KiB |
| `09_dp_search` | 249 ms / 36.8 KiB | 2253 ms / 1975.4 KiB | 468 ms / 86.5 KiB | 613 ms / 282.5 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.474 ms | 1.890 ms | 2.455 ms | 3.486 ms | 2.36x | 1.84x | 1.42x |
| `nbody` | `optimized` | 2.219 ms | 2.337 ms | 2.498 ms | 3.402 ms | 1.53x | 1.46x | 1.36x |
| `mandelbrot` | `idiomatic` | 9.191 ms | 9.262 ms | 9.263 ms | 8.395 ms | 0.91x | 0.91x | 0.91x |
| `mandelbrot` | `optimized` | 643.55 us | 678.53 us | 1.415 ms | 398.98 us | 0.62x | 0.59x | 0.28x |
| `matmul` | `idiomatic` | 1.570 ms | 1.604 ms | 1.933 ms | 1.967 ms | 1.25x | 1.23x | 1.02x |
| `matmul` | `optimized` | 104.31 us | 152.96 us | 569.58 us | 133.59 us | 1.28x | 0.87x | 0.23x |
| `spectral_norm` | `idiomatic` | 6.433 ms | 4.320 ms | 6.896 ms | 6.765 ms | 1.05x | 1.57x | 0.98x |
| `spectral_norm` | `optimized` | 2.036 ms | 2.033 ms | 6.482 ms | 1.585 ms | 0.78x | 0.78x | 0.24x |
| `raytrace_spheres` | `idiomatic` | 516.49 us | 553.35 us | 646.12 us | 874.27 us | 1.69x | 1.58x | 1.35x |
| `raytrace_spheres` | `optimized` | 392.32 us | 447.89 us | 455.35 us | 627.30 us | 1.60x | 1.40x | 1.38x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 758.46 us | 749.50 us | 1.079 ms | 1.746 ms | 2.30x | 2.33x | 1.62x |
| `sieve` | `optimized` | 484.60 us | 493.11 us | 553.33 us | 548.90 us | 1.13x | 1.11x | 0.99x |
| `sha256` | `idiomatic` | 689.56 us | 786.33 us | 687.69 us | 1.199 ms | 1.74x | 1.53x | 1.74x |
| `sha256` | `optimized` | 648.93 us | 692.60 us | 677.66 us | 969.11 us | 1.49x | 1.40x | 1.43x |
| `chacha20` | `idiomatic` | 1.250 ms | 1.365 ms | 1.595 ms | 2.490 ms | 1.99x | 1.82x | 1.56x |
| `chacha20` | `optimized` | 188.06 us | 189.09 us | 552.35 us | 376.03 us | 2.00x | 1.99x | 0.68x |
| `fft` | `idiomatic` | 126.23 us | 137.82 us | 144.18 us | 190.17 us | 1.51x | 1.38x | 1.32x |
| `fft` | `optimized` | 91.66 us | 72.00 us | 119.65 us | 97.13 us | 1.06x | 1.35x | 0.81x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 117.19 us | 63.18 us | 72.68 us | 129.70 us | 1.11x | 2.05x | 1.78x |
| `json_parse` | `optimized` | 61.81 us | 59.59 us | 103.80 us | 94.34 us | 1.53x | 1.58x | 0.91x |
| `csv_parse` | `idiomatic` | 424.59 us | 592.12 us | 409.88 us | 848.43 us | 2.00x | 1.43x | 2.07x |
| `csv_parse` | `optimized` | 278.16 us | 286.54 us | 496.56 us | 437.62 us | 1.57x | 1.53x | 0.88x |
| `base64` | `idiomatic` | 229.93 us | 264.20 us | 269.38 us | 445.89 us | 1.94x | 1.69x | 1.66x |
| `base64` | `optimized` | 208.30 us | 210.60 us | 397.65 us | 246.07 us | 1.18x | 1.17x | 0.62x |
| `lz_compress` | `idiomatic` | 194.37 us | 253.55 us | 272.02 us | 354.05 us | 1.82x | 1.40x | 1.30x |
| `lz_compress` | `optimized` | 183.23 us | 182.51 us | 283.84 us | 232.55 us | 1.27x | 1.27x | 0.82x |
| `expr_eval` | `idiomatic` | 270.06 us | 236.94 us | 344.26 us | 720.39 us | 2.67x | 3.04x | 2.09x |
| `expr_eval` | `optimized` | 259.94 us | 312.51 us | 290.26 us | 474.83 us | 1.83x | 1.52x | 1.64x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.719 ms | 958.23 us | 1.406 ms | 2.510 ms | 0.33x | 2.62x | 1.78x |
| `sort_u64` | `optimized` | 649.71 us | 678.05 us | 789.24 us | 936.10 us | 1.44x | 1.38x | 1.19x |
| `sort_u32` | `idiomatic` | 7.621 ms | 967.27 us | 1.390 ms | 2.500 ms | 0.33x | 2.58x | 1.80x |
| `sort_u32` | `optimized` | 311.16 us | 310.64 us | 359.14 us | 448.45 us | 1.44x | 1.44x | 1.25x |
| `binary_search` | `idiomatic` | 6.449 ms | 2.075 ms | 6.701 ms | 7.602 ms | 1.18x | 3.66x | 1.13x |
| `binary_search` | `optimized` | 6.299 ms | 2.066 ms | 2.160 ms | 1.774 ms | 0.28x | 0.86x | 0.82x |
| `string_search` | `idiomatic` | 2.733 ms | 3.130 ms | 2.478 ms | 4.825 ms | 1.77x | 1.54x | 1.95x |
| `string_search` | `optimized` | 366.15 us | 410.62 us | 2.033 ms | 792.95 us | 2.17x | 1.93x | 0.39x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 937.43 us | 746.12 us | 740.00 us | 1.129 ms | 1.20x | 1.51x | 1.53x |
| `dijkstra` | `optimized` | 361.74 us | 373.60 us | 414.03 us | 157.24 us | 0.43x | 0.42x | 0.38x |
| `kruskal_mst` | `idiomatic` | 4.597 ms | 715.62 us | 1.020 ms | 2.255 ms | 0.49x | 3.15x | 2.21x |
| `kruskal_mst` | `optimized` | 184.82 us | 224.12 us | 227.15 us | 329.17 us | 1.78x | 1.47x | 1.45x |
| `graph_scc_bfs` | `idiomatic` | 282.54 us | 405.31 us | 453.72 us | 790.74 us | 2.80x | 1.95x | 1.74x |
| `graph_scc_bfs` | `optimized` | 384.48 us | 281.83 us | 413.40 us | 611.99 us | 1.59x | 2.17x | 1.48x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.997 ms | 4.891 ms | 2.377 ms | 4.116 ms | 1.37x | 0.84x | 1.73x |
| `hashmap_u64` | `optimized` | 1.012 ms | 1.192 ms | 1.144 ms | 1.408 ms | 1.39x | 1.18x | 1.23x |
| `hashmap_str` | `idiomatic` | 322.00 us | 1.298 ms | 323.96 us | 1.184 ms | 3.68x | 0.91x | 3.66x |
| `hashmap_str` | `optimized` | 112.95 us | 123.00 us | 399.08 us | 95.28 us | 0.84x | 0.77x | 0.24x |
| `btree_ordered` | `stdlib` | 4.080 ms | 3.738 ms | 5.308 ms | 5.255 ms | 1.29x | 1.41x | 0.99x |
| `bitset_ops` | `idiomatic` | 909.89 us | 951.24 us | 4.489 ms | 1.744 ms | 1.92x | 1.83x | 0.39x |
| `bitset_ops` | `optimized` | 176.25 us | 176.78 us | 407.24 us | 279.02 us | 1.58x | 1.58x | 0.69x |
| `lru_cache` | `stdlib` | 622.49 us | 2.046 ms | 938.38 us | 1.895 ms | 3.04x | 0.93x | 2.02x |
| `fenwick_tree` | `stdlib` | 3.646 ms | 2.615 ms | 2.900 ms | 2.963 ms | 0.81x | 1.13x | 1.02x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 111.53 us | 103.39 us | 209.97 us | 159.76 us | 1.43x | 1.55x | 0.76x |
| `lu_solve` | `optimized` | 84.43 us | 79.83 us | 193.42 us | 151.55 us | 1.79x | 1.90x | 0.78x |
| `conv2d_blur` | `idiomatic` | 257.77 us | 260.06 us | 591.03 us | 324.90 us | 1.26x | 1.25x | 0.55x |
| `conv2d_blur` | `optimized` | 105.43 us | 101.96 us | 198.95 us | 189.33 us | 1.80x | 1.86x | 0.95x |
| `prefix_hist` | `idiomatic` | 116.69 us | 178.59 us | 140.71 us | 286.62 us | 2.46x | 1.60x | 2.04x |
| `prefix_hist` | `optimized` | 83.11 us | 89.71 us | 91.50 us | 155.31 us | 1.87x | 1.73x | 1.70x |
| `monte_carlo_pi` | `idiomatic` | 3.568 ms | 2.658 ms | 3.973 ms | 4.154 ms | 1.16x | 1.56x | 1.05x |
| `monte_carlo_pi` | `optimized` | 855.73 us | 923.09 us | 2.450 ms | 1.086 ms | 1.27x | 1.18x | 0.44x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.748 ms | 1.809 ms | 1.778 ms | 1.752 ms | 1.00x | 0.97x | 0.99x |
| `crc32` | `optimized` | 606.09 us | 595.68 us | 621.22 us | 344.70 us | 0.57x | 0.58x | 0.55x |
| `xxhash64` | `idiomatic` | 143.14 us | 230.62 us | 366.14 us | 315.50 us | 2.20x | 1.37x | 0.86x |
| `xxhash64` | `optimized` | 42.51 us | 42.66 us | 184.40 us | 60.59 us | 1.43x | 1.42x | 0.33x |
| `varint_codec` | `idiomatic` | 1.099 ms | 1.252 ms | 1.251 ms | 1.625 ms | 1.48x | 1.30x | 1.30x |
| `varint_codec` | `optimized` | 754.79 us | 756.00 us | 774.38 us | 1.038 ms | 1.38x | 1.37x | 1.34x |
| `utf8_count` | `idiomatic` | 165.20 us | 195.35 us | 133.68 us | 300.50 us | 1.82x | 1.54x | 2.25x |
| `utf8_count` | `optimized` | 61.04 us | 65.68 us | 71.73 us | 34.67 us | 0.57x | 0.53x | 0.48x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 280.59 us | 317.64 us | 228.40 us | 426.26 us | 1.52x | 1.34x | 1.87x |
| `knapsack_dp` | `optimized` | 183.37 us | 196.52 us | 175.56 us | 68.31 us | 0.37x | 0.35x | 0.39x |
| `edit_distance` | `idiomatic` | 521.63 us | 631.61 us | 279.12 us | 421.98 us | 0.81x | 0.67x | 1.51x |
| `edit_distance` | `optimized` | 11.56 us | 12.49 us | 11.87 us | 14.11 us | 1.22x | 1.13x | 1.19x |
| `nqueens_bt` | `idiomatic` | 26.285 ms | 28.670 ms | 25.771 ms | 46.104 ms | 1.75x | 1.61x | 1.79x |
| `nqueens_bt` | `optimized` | 4.173 ms | 4.259 ms | 3.850 ms | 2.459 ms | 0.59x | 0.58x | 0.64x |
| `astar_grid` | `idiomatic` | 1.525 ms | 1.067 ms | 1.394 ms | 1.898 ms | 1.25x | 1.78x | 1.36x |
| `astar_grid` | `optimized` | 907.60 us | 851.95 us | 951.83 us | 905.53 us | 1.00x | 1.06x | 0.95x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
