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
| Clang C | 75 | 1.3203× | 15 |
| Rust | 75 | 1.3781× | 15 |
| Upstream Goose | 75 | 1.0763× | 30 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.96x | 1.23x | 1.32x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.92x | 1.00x | 1.51x |
| Best-Case Optimized | 36 | 1.00x | 1.00x | 1.52x | 1.14x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.08x | 1.66x | 1.25x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.06x | 1.37x | 1.62x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 1.03x | 1.25x | 1.64x |
| Sorting & Substring Search | 8 | 1.00x | 0.46x | 0.74x | 0.96x |
| Graph Algorithms | 6 | 1.00x | 0.69x | 0.84x | 1.19x |
| Standard Library & Data Structures | 9 | 1.00x | 1.33x | 1.39x | 1.52x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.02x | 1.69x | 1.59x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.12x | 1.38x | 1.22x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.01x | 0.91x | 1.00x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 431 ms / 48.7 KiB | 2017 ms / 1993.8 KiB | 479 ms / 94.9 KiB | 553 ms / 305.9 KiB |
| `02_int_crypto` | 463 ms / 32.6 KiB | 1881 ms / 1967.3 KiB | 484 ms / 94.7 KiB | 554 ms / 287.4 KiB |
| `03_parsing_codecs` | 398 ms / 33.0 KiB | 2114 ms / 1983.0 KiB | 669 ms / 99.0 KiB | 566 ms / 300.2 KiB |
| `04_sorting_search` | 395 ms / 41.0 KiB | 1971 ms / 1994.2 KiB | 477 ms / 91.2 KiB | 548 ms / 286.1 KiB |
| `05_graphs` | 207 ms / 33.2 KiB | 1777 ms / 1969.8 KiB | 433 ms / 90.6 KiB | 551 ms / 289.2 KiB |
| `06_stdlib_collections` | 452 ms / 41.2 KiB | 2171 ms / 2023.5 KiB | 628 ms / 99.0 KiB | 567 ms / 280.7 KiB |
| `07_numerical_linalg` | 465 ms / 49.0 KiB | 1884 ms / 1991.4 KiB | 384 ms / 86.7 KiB | 574 ms / 283.8 KiB |
| `08_codecs_hashing` | 179 ms / 24.7 KiB | 1772 ms / 1966.3 KiB | 331 ms / 86.5 KiB | 550 ms / 278.8 KiB |
| `09_dp_search` | 226 ms / 36.8 KiB | 1806 ms / 1975.4 KiB | 371 ms / 86.5 KiB | 552 ms / 282.0 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.309 ms | 1.710 ms | 2.351 ms | 3.816 ms | 2.91x | 2.23x | 1.62x |
| `nbody` | `optimized` | 1.973 ms | 2.213 ms | 2.296 ms | 3.103 ms | 1.57x | 1.40x | 1.35x |
| `mandelbrot` | `idiomatic` | 8.223 ms | 8.410 ms | 8.474 ms | 7.691 ms | 0.94x | 0.91x | 0.91x |
| `mandelbrot` | `optimized` | 576.00 us | 616.10 us | 1.316 ms | 361.04 us | 0.63x | 0.59x | 0.27x |
| `matmul` | `idiomatic` | 1.391 ms | 1.430 ms | 1.510 ms | 1.740 ms | 1.25x | 1.22x | 1.15x |
| `matmul` | `optimized` | 93.78 us | 138.52 us | 513.96 us | 120.39 us | 1.28x | 0.87x | 0.23x |
| `spectral_norm` | `idiomatic` | 5.864 ms | 3.894 ms | 6.382 ms | 6.071 ms | 1.04x | 1.56x | 0.95x |
| `spectral_norm` | `optimized` | 1.840 ms | 1.817 ms | 6.138 ms | 1.430 ms | 0.78x | 0.79x | 0.23x |
| `raytrace_spheres` | `idiomatic` | 464.94 us | 504.83 us | 584.27 us | 780.43 us | 1.68x | 1.55x | 1.34x |
| `raytrace_spheres` | `optimized` | 351.12 us | 432.56 us | 408.00 us | 561.34 us | 1.60x | 1.30x | 1.38x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 623.52 us | 674.07 us | 1.044 ms | 1.644 ms | 2.64x | 2.44x | 1.58x |
| `sieve` | `optimized` | 438.57 us | 463.27 us | 527.74 us | 491.22 us | 1.12x | 1.06x | 0.93x |
| `sha256` | `idiomatic` | 621.04 us | 737.99 us | 662.02 us | 1.103 ms | 1.78x | 1.49x | 1.67x |
| `sha256` | `optimized` | 593.65 us | 637.16 us | 656.20 us | 895.23 us | 1.51x | 1.41x | 1.36x |
| `chacha20` | `idiomatic` | 1.138 ms | 1.356 ms | 1.446 ms | 2.316 ms | 2.04x | 1.71x | 1.60x |
| `chacha20` | `optimized` | 181.60 us | 185.02 us | 507.00 us | 351.66 us | 1.94x | 1.90x | 0.69x |
| `fft` | `idiomatic` | 121.37 us | 133.96 us | 134.82 us | 178.25 us | 1.47x | 1.33x | 1.32x |
| `fft` | `optimized` | 83.45 us | 67.28 us | 111.71 us | 88.35 us | 1.06x | 1.31x | 0.79x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 109.00 us | 60.53 us | 68.82 us | 152.00 us | 1.39x | 2.51x | 2.21x |
| `json_parse` | `optimized` | 56.45 us | 57.69 us | 96.65 us | 78.42 us | 1.39x | 1.36x | 0.81x |
| `csv_parse` | `idiomatic` | 420.72 us | 562.36 us | 378.05 us | 766.33 us | 1.82x | 1.36x | 2.03x |
| `csv_parse` | `optimized` | 261.75 us | 273.31 us | 463.18 us | 399.87 us | 1.53x | 1.46x | 0.86x |
| `base64` | `idiomatic` | 214.21 us | 252.82 us | 250.82 us | 421.93 us | 1.97x | 1.67x | 1.68x |
| `base64` | `optimized` | 200.99 us | 202.13 us | 361.61 us | 235.94 us | 1.17x | 1.17x | 0.65x |
| `lz_compress` | `idiomatic` | 189.37 us | 242.01 us | 248.23 us | 319.00 us | 1.68x | 1.32x | 1.29x |
| `lz_compress` | `optimized` | 176.03 us | 173.11 us | 257.73 us | 198.40 us | 1.13x | 1.15x | 0.77x |
| `expr_eval` | `idiomatic` | 258.86 us | 231.28 us | 315.23 us | 692.49 us | 2.68x | 2.99x | 2.20x |
| `expr_eval` | `optimized` | 243.86 us | 298.03 us | 265.29 us | 547.33 us | 2.24x | 1.84x | 2.06x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.127 ms | 894.68 us | 1.311 ms | 3.523 ms | 0.49x | 3.94x | 2.69x |
| `sort_u64` | `optimized` | 590.62 us | 616.06 us | 735.36 us | 849.87 us | 1.44x | 1.38x | 1.16x |
| `sort_u32` | `idiomatic` | 7.001 ms | 879.43 us | 1.286 ms | 3.621 ms | 0.52x | 4.12x | 2.81x |
| `sort_u32` | `optimized` | 280.28 us | 281.59 us | 339.20 us | 420.37 us | 1.50x | 1.49x | 1.24x |
| `binary_search` | `idiomatic` | 5.737 ms | 1.837 ms | 6.112 ms | 6.717 ms | 1.17x | 3.66x | 1.10x |
| `binary_search` | `optimized` | 5.745 ms | 1.821 ms | 1.929 ms | 1.813 ms | 0.32x | 1.00x | 0.94x |
| `string_search` | `idiomatic` | 2.542 ms | 2.982 ms | 2.283 ms | 4.443 ms | 1.75x | 1.49x | 1.95x |
| `string_search` | `optimized` | 348.01 us | 375.58 us | 1.873 ms | 705.77 us | 2.03x | 1.88x | 0.38x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 878.59 us | 679.75 us | 666.75 us | 1.059 ms | 1.20x | 1.56x | 1.59x |
| `dijkstra` | `optimized` | 339.30 us | 342.14 us | 364.93 us | 136.56 us | 0.40x | 0.40x | 0.37x |
| `kruskal_mst` | `idiomatic` | 4.364 ms | 646.46 us | 921.38 us | 2.755 ms | 0.63x | 4.26x | 2.99x |
| `kruskal_mst` | `optimized` | 175.92 us | 197.57 us | 212.27 us | 300.39 us | 1.71x | 1.52x | 1.42x |
| `graph_scc_bfs` | `idiomatic` | 262.11 us | 332.80 us | 422.89 us | 882.91 us | 3.37x | 2.65x | 2.09x |
| `graph_scc_bfs` | `optimized` | 360.06 us | 236.90 us | 385.81 us | 568.73 us | 1.58x | 2.40x | 1.47x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.640 ms | 4.361 ms | 2.080 ms | 3.763 ms | 1.43x | 0.86x | 1.81x |
| `hashmap_u64` | `optimized` | 931.92 us | 1.029 ms | 1.014 ms | 1.284 ms | 1.38x | 1.25x | 1.27x |
| `hashmap_str` | `idiomatic` | 314.04 us | 1.212 ms | 300.74 us | 1.151 ms | 3.66x | 0.95x | 3.83x |
| `hashmap_str` | `optimized` | 118.67 us | 112.61 us | 238.16 us | 89.69 us | 0.76x | 0.80x | 0.38x |
| `btree_ordered` | `stdlib` | 3.731 ms | 3.407 ms | 3.843 ms | 4.794 ms | 1.28x | 1.41x | 1.25x |
| `bitset_ops` | `idiomatic` | 845.37 us | 857.39 us | 4.082 ms | 1.590 ms | 1.88x | 1.85x | 0.39x |
| `bitset_ops` | `optimized` | 156.77 us | 163.60 us | 380.22 us | 231.13 us | 1.47x | 1.41x | 0.61x |
| `lru_cache` | `stdlib` | 588.81 us | 1.909 ms | 890.18 us | 1.757 ms | 2.98x | 0.92x | 1.97x |
| `fenwick_tree` | `stdlib` | 3.480 ms | 2.204 ms | 2.285 ms | 2.676 ms | 0.77x | 1.21x | 1.17x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 102.84 us | 97.95 us | 199.20 us | 152.35 us | 1.48x | 1.56x | 0.76x |
| `lu_solve` | `optimized` | 80.32 us | 77.81 us | 183.68 us | 144.19 us | 1.80x | 1.85x | 0.79x |
| `conv2d_blur` | `idiomatic` | 248.97 us | 247.80 us | 566.55 us | 306.18 us | 1.23x | 1.24x | 0.54x |
| `conv2d_blur` | `optimized` | 100.42 us | 101.32 us | 187.09 us | 151.25 us | 1.51x | 1.49x | 0.81x |
| `prefix_hist` | `idiomatic` | 116.72 us | 169.59 us | 131.94 us | 310.73 us | 2.66x | 1.83x | 2.36x |
| `prefix_hist` | `optimized` | 78.79 us | 84.24 us | 86.46 us | 168.35 us | 2.14x | 2.00x | 1.95x |
| `monte_carlo_pi` | `idiomatic` | 3.416 ms | 2.542 ms | 3.652 ms | 4.017 ms | 1.18x | 1.58x | 1.10x |
| `monte_carlo_pi` | `optimized` | 828.70 us | 890.64 us | 2.260 ms | 1.021 ms | 1.23x | 1.15x | 0.45x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.661 ms | 1.658 ms | 1.659 ms | 1.685 ms | 1.01x | 1.02x | 1.02x |
| `crc32` | `optimized` | 530.20 us | 545.22 us | 561.24 us | 333.41 us | 0.63x | 0.61x | 0.59x |
| `xxhash64` | `idiomatic` | 135.34 us | 217.98 us | 333.77 us | 305.84 us | 2.26x | 1.40x | 0.92x |
| `xxhash64` | `optimized` | 40.29 us | 40.45 us | 175.99 us | 58.71 us | 1.46x | 1.45x | 0.33x |
| `varint_codec` | `idiomatic` | 1.010 ms | 1.187 ms | 1.177 ms | 1.578 ms | 1.56x | 1.33x | 1.34x |
| `varint_codec` | `optimized` | 726.49 us | 701.75 us | 705.82 us | 979.55 us | 1.35x | 1.40x | 1.39x |
| `utf8_count` | `idiomatic` | 151.85 us | 173.93 us | 121.97 us | 277.98 us | 1.83x | 1.60x | 2.28x |
| `utf8_count` | `optimized` | 54.43 us | 62.92 us | 69.06 us | 32.10 us | 0.59x | 0.51x | 0.46x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 268.83 us | 278.37 us | 220.93 us | 402.00 us | 1.50x | 1.44x | 1.82x |
| `knapsack_dp` | `optimized` | 177.41 us | 176.72 us | 173.00 us | 66.82 us | 0.38x | 0.38x | 0.39x |
| `edit_distance` | `idiomatic` | 500.70 us | 587.73 us | 271.46 us | 405.62 us | 0.81x | 0.69x | 1.49x |
| `edit_distance` | `optimized` | 10.82 us | 11.73 us | 11.40 us | 13.27 us | 1.23x | 1.13x | 1.16x |
| `nqueens_bt` | `idiomatic` | 24.123 ms | 26.414 ms | 24.567 ms | 39.342 ms | 1.63x | 1.49x | 1.60x |
| `nqueens_bt` | `optimized` | 3.864 ms | 3.973 ms | 3.689 ms | 2.348 ms | 0.61x | 0.59x | 0.64x |
| `astar_grid` | `idiomatic` | 1.423 ms | 1.031 ms | 1.343 ms | 2.416 ms | 1.70x | 2.34x | 1.80x |
| `astar_grid` | `optimized` | 825.61 us | 817.24 us | 889.74 us | 885.22 us | 1.07x | 1.08x | 0.99x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
