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
| Clang C | 75 | 1.2911× | 15 |
| Rust | 75 | 1.3604× | 14 |
| Upstream Goose | 75 | 1.0601× | 30 |

## Executive Summary (Geometric Mean Relative to C = 1.00x, lower is faster)

| Scope | Cases | C | Rust | Goose | Dewdrop |
| --- | ---: | ---: | ---: | ---: | ---: |
| **All benchmarks** | 75 | 1.00x | 0.95x | 1.22x | 1.29x |
| Idiomatic / Stdlib | 39 | 1.00x | 0.91x | 1.00x | 1.47x |
| Best-Case Optimized | 36 | 1.00x | 0.99x | 1.51x | 1.12x |
| Floating-Point & Scientific Computing | 10 | 1.00x | 1.07x | 1.63x | 1.21x |
| Integer, Cryptography, Bitwise & DSP | 8 | 1.00x | 1.03x | 1.34x | 1.60x |
| Parsing, SIMD JSON, Text & Codecs | 10 | 1.00x | 0.99x | 1.25x | 1.59x |
| Sorting & Substring Search | 8 | 1.00x | 0.45x | 0.71x | 0.85x |
| Graph Algorithms | 6 | 1.00x | 0.71x | 0.85x | 1.12x |
| Standard Library & Data Structures | 9 | 1.00x | 1.29x | 1.34x | 1.47x |
| Linear Algebra, Image Filtering & Numerical Simulation | 8 | 1.00x | 1.03x | 1.78x | 1.65x |
| Checksums, Streaming Hashing, Varints & UTF-8 | 8 | 1.00x | 1.12x | 1.39x | 1.22x |
| Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding | 8 | 1.00x | 1.03x | 0.90x | 1.06x |

## Build Speed & Static Binary Size

| Suite | C Build / Size | Rust Build / Size | Goose Build / Size | Dewdrop Build / Size |
| --- | --- | --- | --- | --- |
| `01_float_sci` | 430 ms / 48.7 KiB | 2123 ms / 1993.8 KiB | 490 ms / 94.9 KiB | 549 ms / 303.2 KiB |
| `02_int_crypto` | 472 ms / 32.6 KiB | 1957 ms / 1967.3 KiB | 474 ms / 94.7 KiB | 554 ms / 286.9 KiB |
| `03_parsing_codecs` | 383 ms / 33.0 KiB | 2021 ms / 1983.0 KiB | 660 ms / 99.0 KiB | 582 ms / 298.9 KiB |
| `04_sorting_search` | 467 ms / 41.0 KiB | 2197 ms / 1994.2 KiB | 490 ms / 91.2 KiB | 548 ms / 284.2 KiB |
| `05_graphs` | 207 ms / 33.2 KiB | 1896 ms / 1969.8 KiB | 459 ms / 90.6 KiB | 608 ms / 286.5 KiB |
| `06_stdlib_collections` | 504 ms / 41.2 KiB | 2512 ms / 2023.5 KiB | 700 ms / 99.0 KiB | 600 ms / 280.2 KiB |
| `07_numerical_linalg` | 484 ms / 49.0 KiB | 2200 ms / 1991.4 KiB | 410 ms / 86.7 KiB | 596 ms / 283.2 KiB |
| `08_codecs_hashing` | 198 ms / 24.7 KiB | 2074 ms / 1966.3 KiB | 362 ms / 86.5 KiB | 601 ms / 278.3 KiB |
| `09_dp_search` | 250 ms / 36.8 KiB | 2142 ms / 1975.4 KiB | 460 ms / 86.5 KiB | 678 ms / 281.4 KiB |

## Floating-Point & Scientific Computing (`01_float_sci`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `nbody` | `idiomatic` | 1.414 ms | 1.847 ms | 2.413 ms | 3.286 ms | 2.32x | 1.78x | 1.36x |
| `nbody` | `optimized` | 2.154 ms | 2.265 ms | 2.437 ms | 3.300 ms | 1.53x | 1.46x | 1.35x |
| `mandelbrot` | `idiomatic` | 8.807 ms | 9.011 ms | 9.133 ms | 8.287 ms | 0.94x | 0.92x | 0.91x |
| `mandelbrot` | `optimized` | 619.45 us | 662.93 us | 1.390 ms | 389.58 us | 0.63x | 0.59x | 0.28x |
| `matmul` | `idiomatic` | 1.502 ms | 1.536 ms | 1.545 ms | 1.798 ms | 1.20x | 1.17x | 1.16x |
| `matmul` | `optimized` | 99.72 us | 149.69 us | 545.14 us | 122.96 us | 1.23x | 0.82x | 0.23x |
| `spectral_norm` | `idiomatic` | 6.247 ms | 4.173 ms | 6.759 ms | 6.517 ms | 1.04x | 1.56x | 0.96x |
| `spectral_norm` | `optimized` | 1.988 ms | 1.966 ms | 6.525 ms | 1.535 ms | 0.77x | 0.78x | 0.24x |
| `raytrace_spheres` | `idiomatic` | 499.17 us | 545.46 us | 632.15 us | 842.62 us | 1.69x | 1.54x | 1.33x |
| `raytrace_spheres` | `optimized` | 379.38 us | 440.90 us | 441.44 us | 604.54 us | 1.59x | 1.37x | 1.37x |

## Integer, Cryptography, Bitwise & DSP (`02_int_crypto`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sieve` | `idiomatic` | 656.97 us | 705.92 us | 1.087 ms | 1.761 ms | 2.68x | 2.49x | 1.62x |
| `sieve` | `optimized` | 466.96 us | 484.38 us | 544.08 us | 521.29 us | 1.12x | 1.08x | 0.96x |
| `sha256` | `idiomatic` | 653.59 us | 766.13 us | 673.38 us | 1.128 ms | 1.73x | 1.47x | 1.68x |
| `sha256` | `optimized` | 631.59 us | 673.41 us | 643.33 us | 923.07 us | 1.46x | 1.37x | 1.43x |
| `chacha20` | `idiomatic` | 1.223 ms | 1.338 ms | 1.497 ms | 2.386 ms | 1.95x | 1.78x | 1.59x |
| `chacha20` | `optimized` | 186.84 us | 187.91 us | 528.95 us | 353.07 us | 1.89x | 1.88x | 0.67x |
| `fft` | `idiomatic` | 122.77 us | 137.24 us | 138.55 us | 177.23 us | 1.44x | 1.29x | 1.28x |
| `fft` | `optimized` | 88.66 us | 68.09 us | 114.27 us | 93.42 us | 1.05x | 1.37x | 0.82x |

## Parsing, SIMD JSON, Text & Codecs (`03_parsing_codecs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `json_parse` | `idiomatic` | 116.82 us | 58.69 us | 71.71 us | 152.04 us | 1.30x | 2.59x | 2.12x |
| `json_parse` | `optimized` | 63.08 us | 57.37 us | 100.45 us | 79.75 us | 1.26x | 1.39x | 0.79x |
| `csv_parse` | `idiomatic` | 455.59 us | 560.56 us | 399.16 us | 790.33 us | 1.73x | 1.41x | 1.98x |
| `csv_parse` | `optimized` | 270.16 us | 278.04 us | 475.34 us | 412.06 us | 1.53x | 1.48x | 0.87x |
| `base64` | `idiomatic` | 228.47 us | 252.95 us | 255.99 us | 420.77 us | 1.84x | 1.66x | 1.64x |
| `base64` | `optimized` | 201.79 us | 201.40 us | 373.00 us | 231.90 us | 1.15x | 1.15x | 0.62x |
| `lz_compress` | `idiomatic` | 189.96 us | 242.48 us | 256.70 us | 328.86 us | 1.73x | 1.36x | 1.28x |
| `lz_compress` | `optimized` | 175.68 us | 173.02 us | 269.01 us | 211.20 us | 1.20x | 1.22x | 0.79x |
| `expr_eval` | `idiomatic` | 257.47 us | 234.34 us | 326.21 us | 724.32 us | 2.81x | 3.09x | 2.22x |
| `expr_eval` | `optimized` | 239.93 us | 284.72 us | 269.60 us | 466.71 us | 1.95x | 1.64x | 1.73x |

## Sorting & Substring Search (`04_sorting_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `sort_u64` | `idiomatic` | 7.613 ms | 918.86 us | 1.326 ms | 2.537 ms | 0.33x | 2.76x | 1.91x |
| `sort_u64` | `optimized` | 626.75 us | 639.58 us | 761.00 us | 866.59 us | 1.38x | 1.35x | 1.14x |
| `sort_u32` | `idiomatic` | 7.462 ms | 900.90 us | 1.319 ms | 2.476 ms | 0.33x | 2.75x | 1.88x |
| `sort_u32` | `optimized` | 296.44 us | 291.18 us | 343.93 us | 441.16 us | 1.49x | 1.52x | 1.28x |
| `binary_search` | `idiomatic` | 5.954 ms | 1.909 ms | 6.325 ms | 7.370 ms | 1.24x | 3.86x | 1.17x |
| `binary_search` | `optimized` | 5.960 ms | 1.899 ms | 1.969 ms | 1.671 ms | 0.28x | 0.88x | 0.85x |
| `string_search` | `idiomatic` | 2.622 ms | 2.991 ms | 2.361 ms | 4.590 ms | 1.75x | 1.53x | 1.94x |
| `string_search` | `optimized` | 385.37 us | 391.12 us | 1.913 ms | 759.94 us | 1.97x | 1.94x | 0.40x |

## Graph Algorithms (`05_graphs`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `dijkstra` | `idiomatic` | 901.22 us | 706.17 us | 694.27 us | 1.101 ms | 1.22x | 1.56x | 1.59x |
| `dijkstra` | `optimized` | 348.33 us | 345.81 us | 392.12 us | 144.20 us | 0.41x | 0.42x | 0.37x |
| `kruskal_mst` | `idiomatic` | 4.358 ms | 667.45 us | 947.47 us | 2.196 ms | 0.50x | 3.29x | 2.32x |
| `kruskal_mst` | `optimized` | 179.59 us | 205.15 us | 221.27 us | 315.55 us | 1.76x | 1.54x | 1.43x |
| `graph_scc_bfs` | `idiomatic` | 277.01 us | 349.98 us | 433.41 us | 802.94 us | 2.90x | 2.29x | 1.85x |
| `graph_scc_bfs` | `optimized` | 372.44 us | 266.19 us | 393.18 us | 575.49 us | 1.55x | 2.16x | 1.46x |

## Standard Library & Data Structures (`06_stdlib_collections`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `hashmap_u64` | `idiomatic` | 2.727 ms | 4.490 ms | 2.141 ms | 3.833 ms | 1.41x | 0.85x | 1.79x |
| `hashmap_u64` | `optimized` | 962.44 us | 1.058 ms | 1.045 ms | 1.301 ms | 1.35x | 1.23x | 1.25x |
| `hashmap_str` | `idiomatic` | 326.98 us | 1.255 ms | 305.19 us | 1.145 ms | 3.50x | 0.91x | 3.75x |
| `hashmap_str` | `optimized` | 124.86 us | 118.91 us | 239.74 us | 92.37 us | 0.74x | 0.78x | 0.39x |
| `btree_ordered` | `stdlib` | 4.332 ms | 3.504 ms | 3.961 ms | 4.929 ms | 1.14x | 1.41x | 1.24x |
| `bitset_ops` | `idiomatic` | 935.02 us | 922.08 us | 4.298 ms | 1.641 ms | 1.75x | 1.78x | 0.38x |
| `bitset_ops` | `optimized` | 173.65 us | 170.54 us | 390.49 us | 230.25 us | 1.33x | 1.35x | 0.59x |
| `lru_cache` | `stdlib` | 626.32 us | 1.854 ms | 904.16 us | 1.855 ms | 2.96x | 1.00x | 2.05x |
| `fenwick_tree` | `stdlib` | 3.552 ms | 2.336 ms | 2.337 ms | 2.878 ms | 0.81x | 1.23x | 1.23x |

## Linear Algebra, Image Filtering & Numerical Simulation (`07_numerical_linalg`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `lu_solve` | `idiomatic` | 106.71 us | 104.29 us | 220.68 us | 153.19 us | 1.44x | 1.47x | 0.69x |
| `lu_solve` | `optimized` | 83.36 us | 79.47 us | 203.20 us | 149.21 us | 1.79x | 1.88x | 0.73x |
| `conv2d_blur` | `idiomatic` | 256.12 us | 264.92 us | 619.23 us | 324.55 us | 1.27x | 1.23x | 0.52x |
| `conv2d_blur` | `optimized` | 103.67 us | 102.81 us | 203.27 us | 154.66 us | 1.49x | 1.50x | 0.76x |
| `prefix_hist` | `idiomatic` | 117.35 us | 178.31 us | 140.27 us | 450.43 us | 3.84x | 2.53x | 3.21x |
| `prefix_hist` | `optimized` | 81.95 us | 88.36 us | 92.81 us | 171.51 us | 2.09x | 1.94x | 1.85x |
| `monte_carlo_pi` | `idiomatic` | 3.542 ms | 2.707 ms | 3.863 ms | 4.120 ms | 1.16x | 1.52x | 1.07x |
| `monte_carlo_pi` | `optimized` | 880.94 us | 918.89 us | 2.499 ms | 1.064 ms | 1.21x | 1.16x | 0.43x |

## Checksums, Streaming Hashing, Varints & UTF-8 (`08_codecs_hashing`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `crc32` | `idiomatic` | 1.685 ms | 1.715 ms | 1.688 ms | 1.721 ms | 1.02x | 1.00x | 1.02x |
| `crc32` | `optimized` | 543.78 us | 556.79 us | 591.03 us | 342.16 us | 0.63x | 0.61x | 0.58x |
| `xxhash64` | `idiomatic` | 138.84 us | 226.78 us | 343.25 us | 314.98 us | 2.27x | 1.39x | 0.92x |
| `xxhash64` | `optimized` | 41.75 us | 41.73 us | 181.76 us | 59.83 us | 1.43x | 1.43x | 0.33x |
| `varint_codec` | `idiomatic` | 1.052 ms | 1.244 ms | 1.226 ms | 1.649 ms | 1.57x | 1.33x | 1.35x |
| `varint_codec` | `optimized` | 736.68 us | 723.52 us | 724.84 us | 980.80 us | 1.33x | 1.36x | 1.35x |
| `utf8_count` | `idiomatic` | 156.39 us | 177.80 us | 126.05 us | 290.06 us | 1.85x | 1.63x | 2.30x |
| `utf8_count` | `optimized` | 56.09 us | 63.45 us | 71.77 us | 33.24 us | 0.59x | 0.52x | 0.46x |

## Dynamic Programming, Bit-Parallel Strings, Backtracking & Pathfinding (`09_dp_search`)

| Benchmark | Variant | C | Rust | Goose | Dewdrop | Dew / C | Dew / Rust | Dew / Goose |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `knapsack_dp` | `idiomatic` | 278.34 us | 363.25 us | 230.65 us | 415.31 us | 1.49x | 1.14x | 1.80x |
| `knapsack_dp` | `optimized` | 182.66 us | 180.73 us | 173.92 us | 69.89 us | 0.38x | 0.39x | 0.40x |
| `edit_distance` | `idiomatic` | 520.24 us | 609.87 us | 277.61 us | 452.72 us | 0.87x | 0.74x | 1.63x |
| `edit_distance` | `optimized` | 11.19 us | 12.13 us | 11.81 us | 14.70 us | 1.31x | 1.21x | 1.24x |
| `nqueens_bt` | `idiomatic` | 25.243 ms | 27.552 ms | 25.525 ms | 52.278 ms | 2.07x | 1.90x | 2.05x |
| `nqueens_bt` | `optimized` | 3.974 ms | 4.103 ms | 3.779 ms | 2.536 ms | 0.64x | 0.62x | 0.67x |
| `astar_grid` | `idiomatic` | 1.489 ms | 1.072 ms | 1.389 ms | 2.504 ms | 1.68x | 2.34x | 1.80x |
| `astar_grid` | `optimized` | 850.05 us | 839.84 us | 916.19 us | 914.16 us | 1.08x | 1.09x | 1.00x |

## Checksum Verification

All benchmark checksums matched across all languages and variants.
